"""MCP server: expose sheet2xml convert tools to Cursor."""

from __future__ import annotations

import json
from pathlib import Path

from mcp.server import MCPServer

from . import __version__
from .musicxml_builder import build_score_xml, write_mxl
from .schema import EXAMPLE, normalize_score

mcp = MCPServer(
    "sheet2xml",
    title="sheet2xml",
    description="Convert sheet music PDFs and images to MusicXML for MuseScore",
    version=__version__,
)


def _write_outputs(
    score: dict,
    output: str,
    *,
    mxl: bool = True,
    save_json: str | None = None,
    title: str | None = None,
    artist: str | None = None,
    album: str | None = None,
    tempo: int | None = None,
) -> dict:
    if title:
        score["title"] = title
    if artist:
        score["artist"] = artist
    if album:
        score["album"] = album
    if tempo:
        score["tempo"] = tempo

    warnings = [
        f"measure {k}: {m['_duration_warning']}"
        for k, m in score["measures"].items()
        if "_duration_warning" in m
    ]

    out = Path(output).expanduser().resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    xml = build_score_xml(score)
    out.write_text(xml, encoding="utf-8")

    result: dict = {
        "musicxml": str(out),
        "bytes": out.stat().st_size,
        "measures": len(score["measures"]),
        "title": score.get("title"),
        "warnings": warnings,
    }

    if save_json:
        jp = Path(save_json).expanduser().resolve()
        jp.write_text(json.dumps(score, indent=2), encoding="utf-8")
        result["json"] = str(jp)

    if mxl:
        mxl_path = out.with_suffix(".mxl")
        write_mxl(xml, str(mxl_path))
        result["mxl"] = str(mxl_path)

    return result


@mcp.tool()
def convert_pdf(
    pdf: str,
    output: str,
    pages: str | None = None,
    title: str | None = None,
    artist: str | None = None,
    album: str | None = None,
    tempo: int | None = None,
    hint: str | None = None,
    model: str | None = None,
    dpi: int = 220,
    batch_size: int = 2,
    save_json: str | None = None,
    mxl: bool = True,
) -> dict:
    """Convert a sheet-music PDF (or page range) to MusicXML for MuseScore.

    Args:
        pdf: Path to the PDF book or score.
        output: Output .musicxml path.
        pages: Optional 1-based page selection, e.g. "2-4,10".
        title: Override title.
        artist: Override artist/composer.
        album: Override album.
        tempo: Override tempo BPM.
        hint: Extra transcription hint (key, time signature, etc.).
        model: Vision model id (default gpt-6-astra).
        dpi: PDF render DPI.
        batch_size: Pages per vision call.
        save_json: Optional path for intermediate score JSON.
        mxl: Also write compressed .mxl next to the MusicXML.
    """
    from .pdf_render import render_pdf_pages
    from .vision import transcribe_images

    pdf_path = Path(pdf).expanduser().resolve()
    if not pdf_path.is_file():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    keep = Path(output).expanduser().resolve().parent / f".sheet2xml_{pdf_path.stem}_pages"
    images = render_pdf_pages(pdf_path, pages=pages, dpi=dpi, out_dir=keep)
    score = transcribe_images(images, model=model, hint=hint, batch_size=batch_size)
    result = _write_outputs(
        score,
        output,
        mxl=mxl,
        save_json=save_json,
        title=title,
        artist=artist,
        album=album,
        tempo=tempo,
    )
    result["pages_rendered"] = [str(p) for p in images]
    return result


@mcp.tool()
def convert_images(
    images: list[str],
    output: str,
    title: str | None = None,
    artist: str | None = None,
    album: str | None = None,
    tempo: int | None = None,
    hint: str | None = None,
    model: str | None = None,
    batch_size: int = 2,
    save_json: str | None = None,
    mxl: bool = True,
) -> dict:
    """Convert sheet-music page images (PNG/JPEG) to MusicXML for MuseScore."""
    from .vision import transcribe_images

    paths = [Path(p).expanduser().resolve() for p in images]
    for p in paths:
        if not p.is_file():
            raise FileNotFoundError(f"image not found: {p}")

    score = transcribe_images(paths, model=model, hint=hint, batch_size=batch_size)
    return _write_outputs(
        score,
        output,
        mxl=mxl,
        save_json=save_json,
        title=title,
        artist=artist,
        album=album,
        tempo=tempo,
    )


@mcp.tool()
def convert_json(
    score_json: str,
    output: str,
    title: str | None = None,
    artist: str | None = None,
    album: str | None = None,
    tempo: int | None = None,
    mxl: bool = True,
) -> dict:
    """Build MusicXML from intermediate score JSON (offline, no API key)."""
    path = Path(score_json).expanduser().resolve()
    score = normalize_score(json.loads(path.read_text(encoding="utf-8")))
    return _write_outputs(
        score,
        output,
        mxl=mxl,
        title=title,
        artist=artist,
        album=album,
        tempo=tempo,
    )


@mcp.tool()
def score_schema() -> dict:
    """Return the intermediate score JSON schema example used by sheet2xml."""
    return EXAMPLE


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
