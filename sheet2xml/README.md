# sheet2xml

Convert any sheet-music **PDF**, **book page**, or **image** to **MusicXML** (`.musicxml` / `.mxl`) for MuseScore.

```bash
export OPENAI_API_KEY=sk-...
```

### uv

```bash
cd sheet2xml

# PDF / book → MusicXML
uv run sheet2xml --from-pdf ~/Downloads/book.pdf --pages 2-4 -o out.musicxml --mxl

# Images → MusicXML
uv run sheet2xml --from-images page1.png page2.png -o out.musicxml --mxl

# Optional: title / hint / keep intermediate JSON
uv run sheet2xml --from-pdf book.pdf --pages 5-7 \
  -o piece.musicxml --mxl \
  --title "Piece" --hint "key Em, 4/4" \
  --save-json piece.json
```

### mise

```bash
cd sheet2xml
mise install   # python + uv from mise.toml

mise exec -- uv run sheet2xml --from-pdf ~/Downloads/book.pdf --pages 2-4 -o out.musicxml --mxl
mise exec -- uv run sheet2xml --from-images page1.png page2.png -o out.musicxml --mxl
```

Use `--pages` for multi-piece books. Review the MusicXML in MuseScore before use.
