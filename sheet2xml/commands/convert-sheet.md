---
name: convert-sheet
description: Convert a sheet-music PDF or page images to MuseScore MusicXML with sheet2xml
---

Convert the sheet music the user points to into MusicXML.

1. Identify the input: PDF path (optional page range) or image paths.
2. Choose an output path ending in `.musicxml` (also write `.mxl`).
3. Call the `sheet2xml` MCP tool `convert_pdf` or `convert_images` with absolute paths.
4. Report the output paths, measure count, and any duration warnings.
5. If warnings appear, offer to edit the saved JSON and re-run `convert_json`.
