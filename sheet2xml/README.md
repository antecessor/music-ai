# sheet2xml

Convert any sheet-music **PDF**, **book**, or **image** to **MusicXML** (`.musicxml` / `.mxl`) for MuseScore.

```bash
export OPENAI_API_KEY=sk-...
```

### uv

```bash
cd sheet2xml

uv run sheet2xml --from-pdf ~/Downloads/book.pdf --pages 2-4 -o out.musicxml --mxl
uv run sheet2xml --from-images page1.png page2.png -o out.musicxml --mxl
```

### mise

```bash
cd sheet2xml
mise install

mise exec -- uv run sheet2xml --from-pdf ~/Downloads/book.pdf --pages 2-4 -o out.musicxml --mxl
mise exec -- uv run sheet2xml --from-images page1.png page2.png -o out.musicxml --mxl
```

### Cursor plugin

Import this `sheet2xml` folder in **Customize → Plugins → Import from Disk**, set `OPENAI_API_KEY`, then use **`/convert-sheet`** or ask the agent to convert a PDF/images (MCP: `convert_pdf`, `convert_images`, `convert_json`).
