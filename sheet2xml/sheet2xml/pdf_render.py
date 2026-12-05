"""Render PDF pages to PNG for vision transcription (pypdfium2)."""

from __future__ import annotations

import re
from pathlib import Path


def parse_page_spec(spec: str | None, page_count: int) -> list[int]:
    """Parse '1-3,5,10-12' (1-based, inclusive) into 0-based page indices."""
    if not spec or not spec.strip():
        return list(range(page_count))
    out: list[int] = []
    for part in re.split(r"\s*,\s*", spec.strip()):
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            start, end = int(a), int(b)
            if start < 1 or end < start or end > page_count:
                raise ValueError(f"page range out of bounds: {part!r} (book has {page_count} pages)")
            out.extend(range(start - 1, end))
        else:
            n = int(part)
            if n < 1 or n > page_count:
                raise ValueError(f"page out of bounds: {n} (book has {page_count} pages)")
            out.append(n - 1)
    # stable unique
    seen: set[int] = set()
    uniq: list[int] = []
    for i in out:
        if i not in seen:
            seen.add(i)
            uniq.append(i)
    return uniq


def render_pdf_pages(
    pdf_path: Path,
    *,
    pages: str | None = None,
    dpi: int = 220,
    out_dir: Path | None = None,
) -> list[Path]:
    """Rasterize selected PDF pages to PNG. Returns paths in page order."""
    try:
        import pypdfium2 as pdfium
    except ImportError as e:
        raise SystemExit(
            "pypdfium2 is required for --from-pdf. Run:\n"
            "  pip install -r requirements.txt"
        ) from e

    pdf_path = Path(pdf_path)
    if not pdf_path.is_file():
        raise FileNotFoundError(pdf_path)

    doc = pdfium.PdfDocument(str(pdf_path))
    page_count = len(doc)
    indices = parse_page_spec(pages, page_count)
    if not indices:
        raise ValueError("no pages selected")

    if out_dir is None:
        out_dir = pdf_path.parent / f".sheet2xml_{pdf_path.stem}_pages"
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    scale = max(dpi, 72) / 72.0
    paths: list[Path] = []
    for i in indices:
        page = doc[i]
        bitmap = page.render(scale=scale)
        pil = bitmap.to_pil()
        # Flatten to RGB PNG (CamScanner scans are often RGB already)
        if pil.mode not in ("RGB", "L"):
            pil = pil.convert("RGB")
        dest = out_dir / f"page_{i + 1:03d}.png"
        pil.save(dest, format="PNG", optimize=True)
        paths.append(dest)
    return paths


def pdf_page_count(pdf_path: Path) -> int:
    try:
        import pypdfium2 as pdfium
    except ImportError as e:
        raise SystemExit(
            "pypdfium2 is required for --from-pdf. Run:\n"
            "  pip install -r requirements.txt"
        ) from e
    return len(pdfium.PdfDocument(str(pdf_path)))
