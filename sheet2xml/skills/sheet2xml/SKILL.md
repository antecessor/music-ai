---
name: sheet2xml
description: >-
  Convert sheet music PDFs, books, or page images into MusicXML (.musicxml/.mxl)
  for MuseScore. Use when the user wants to digitize scores, turn scans into
  editable MusicXML, or run sheet2xml / OMR-style transcription.
---

# sheet2xml

Convert any sheet-music PDF, book page range, or image into MuseScore MusicXML.

## Prefer MCP tools

When the `sheet2xml` MCP server is available, call:

| Tool | When |
|------|------|
| `convert_pdf` | PDF / book → MusicXML (`pages` for ranges like `2-4`) |
| `convert_images` | PNG/JPEG pages → MusicXML |
| `convert_json` | Intermediate score JSON → MusicXML (offline) |
| `score_schema` | Show intermediate JSON shape |

Always pass absolute paths for `pdf`, `images`, and `output`.

## Or CLI via uv / mise

```bash
uv run sheet2xml --from-pdf BOOK.pdf --pages 2-4 -o out.musicxml --mxl
mise exec -- uv run sheet2xml --from-images p1.png p2.png -o out.musicxml --mxl
```

## Workflow

1. Prefer one piece / page range at a time (`--pages` / `pages`).
2. Save intermediate JSON (`save_json` / `--save-json`) when reviewing hard pages.
3. Fix bars whose durations don't match the time signature, then `convert_json`.
4. Open the `.musicxml` or `.mxl` in MuseScore and review before use.

Requires `OPENAI_API_KEY` for PDF/image vision (default model: `gpt-6-astra`).
