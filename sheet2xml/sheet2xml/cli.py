#!/usr/bin/env python3
"""CLI: sheet2xml — PDF / screenshots / JSON → MusicXML (+ optional .mxl)."""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

from . import __version__
from .musicxml_builder import build_score_xml, write_mxl
from .schema import DEFAULT_MODEL, EXAMPLE, normalize_score


def _load_json(path: Path) -> dict:
    return normalize_score(json.loads(path.read_text(encoding="utf-8")))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="sheet2xml",
        description=(
            "Turn guitar notation+TAB PDFs/screenshots (or intermediate JSON) into MusicXML. "
            "Designed for Armik-style scores (standard staff + TAB). "
            f"Default vision model: {DEFAULT_MODEL} (best available OMR-capable GPT)."
        ),
    )
    p.add_argument("--version", action="version", version=f"sheet2xml {__version__}")

    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument(
        "--from-pdf",
        metavar="PDF",
        help="Scanned/printed score PDF (renders pages, then vision; needs API key)",
    )
    src.add_argument(
        "--from-images",
        nargs="+",
        metavar="PNG",
        help="Page screenshot(s) / scans (needs OPENAI_API_KEY + openai package)",
    )
    src.add_argument(
        "--from-json",
        metavar="JSON",
        help="Score JSON already transcribed (offline; no API key)",
    )
    src.add_argument(
        "--print-schema",
        action="store_true",
        help="Print example intermediate JSON schema and exit",
    )

    p.add_argument("-o", "--output", metavar="MUSICXML", help="Output .musicxml path")
    p.add_argument(
        "--mxl",
        nargs="?",
        const="",
        metavar="MXL",
        help="Also write compressed .mxl (default: same stem as -o)",
    )
    p.add_argument("--save-json", metavar="JSON", help="Write/keep intermediate score JSON")
    p.add_argument("--title", help="Override title")
    p.add_argument("--artist", help="Override artist")
    p.add_argument("--album", help="Override album")
    p.add_argument("--tempo", type=int, help="Override tempo BPM")
    p.add_argument(
        "--hint",
        help="Extra transcription hint for the vision model (key, tuning, piece name, etc.)",
    )
    p.add_argument(
        "--model",
        help=f"Vision model id (default: {DEFAULT_MODEL} or $SHEET2XML_MODEL)",
    )
    p.add_argument(
        "--pages",
        help="PDF page selection, 1-based, e.g. '2-4,10' (default: all pages)",
    )
    p.add_argument(
        "--dpi",
        type=int,
        default=220,
        help="PDF render DPI (default: 220; higher helps dense TAB)",
    )
    p.add_argument(
        "--batch-size",
        type=int,
        default=2,
        help="Pages per vision API call (default: 2). Use 1 for hardest pages.",
    )
    p.add_argument(
        "--reasoning-effort",
        choices=["low", "medium", "high", "xhigh", "max"],
        help="Reasoning effort for gpt-6-astra family (default: high)",
    )
    p.add_argument(
        "--keep-pages",
        metavar="DIR",
        help="Keep rendered PDF page PNGs in DIR (default: temp, deleted after)",
    )
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.print_schema:
        print(json.dumps(EXAMPLE, indent=2))
        return 0

    if not args.output:
        print("error: -o/--output is required unless --print-schema", file=sys.stderr)
        return 2

    if args.from_json:
        score = _load_json(Path(args.from_json))
    else:
        from .vision import transcribe_images

        images: list[Path]
        tmp_ctx = None
        if args.from_pdf:
            from .pdf_render import pdf_page_count, render_pdf_pages

            pdf = Path(args.from_pdf)
            if not pdf.is_file():
                print(f"error: PDF not found: {pdf}", file=sys.stderr)
                return 2
            n = pdf_page_count(pdf)
            print(f"PDF {pdf.name}: {n} pages", file=sys.stderr)
            if args.keep_pages:
                page_dir = Path(args.keep_pages)
                page_dir.mkdir(parents=True, exist_ok=True)
            else:
                tmp_ctx = tempfile.TemporaryDirectory(prefix="sheet2xml_pages_")
                page_dir = Path(tmp_ctx.name)
            try:
                images = render_pdf_pages(
                    pdf,
                    pages=args.pages,
                    dpi=args.dpi,
                    out_dir=page_dir,
                )
            except ValueError as e:
                print(f"error: {e}", file=sys.stderr)
                return 2
            print(f"rendered {len(images)} page(s) @ {args.dpi} DPI → {page_dir}", file=sys.stderr)
        else:
            images = [Path(p) for p in args.from_images]
            for img in images:
                if not img.is_file():
                    print(f"error: image not found: {img}", file=sys.stderr)
                    return 2

        try:
            score = transcribe_images(
                images,
                model=args.model,
                hint=args.hint,
                batch_size=args.batch_size,
                reasoning_effort=args.reasoning_effort,
            )
        finally:
            if tmp_ctx is not None:
                tmp_ctx.cleanup()

    if args.title:
        score["title"] = args.title
    if args.artist:
        score["artist"] = args.artist
    if args.album:
        score["album"] = args.album
    if args.tempo:
        score["tempo"] = args.tempo

    # duration warnings
    for k, m in score["measures"].items():
        if "_duration_warning" in m:
            print(f"warning: measure {k}: {m['_duration_warning']}", file=sys.stderr)

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    xml = build_score_xml(score)
    out.write_text(xml, encoding="utf-8")
    print(f"wrote {out} ({out.stat().st_size} bytes, {len(score['measures'])} measures)")

    if args.save_json:
        jp = Path(args.save_json)
        jp.write_text(json.dumps(score, indent=2), encoding="utf-8")
        print(f"wrote {jp}")

    if args.mxl is not None:
        mxl_path = Path(args.mxl) if args.mxl else out.with_suffix(".mxl")
        write_mxl(xml, str(mxl_path))
        print(f"wrote {mxl_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
