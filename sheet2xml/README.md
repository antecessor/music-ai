# sheet2xml

Convert **sheet music** from PDFs or images into **MusicXML** you can open in MuseScore.

Works with scanned books, phone photos, and page screenshots. Best results today are on **standard notation + guitar TAB** layouts (treble staff above, 6-line TAB below). Uses **GPT-6 Astra** by default for vision transcription, with TAB frets as ground truth when present.

## Quick start

```bash
cd sheet2xml
python3 -m pip install -r requirements.txt

export OPENAI_API_KEY=sk-...

# From a PDF (convert one piece / page range at a time)
./run --from-pdf ~/Downloads/my-book.pdf --pages 2-4 \
  -o ../piece.musicxml --mxl \
  --title "Piece Title" --artist "Composer" \
  --save-json /tmp/piece.json \
  --hint "key Em, 4/4, standard tuning"

# From page images
./run --from-images page1.png page2.png \
  -o ../piece.musicxml --mxl \
  --title "Piece Title" --tempo 120 \
  --save-json /tmp/piece.json

# Offline: intermediate JSON → MusicXML (no API key)
./run --from-json examples/example-solo.json -o ../out.musicxml --mxl
```

Keep rendered page previews while tuning:

```bash
./run --from-pdf ~/Downloads/my-book.pdf --pages 5 \
  --keep-pages /tmp/score_pages --batch-size 1 \
  -o /tmp/out.musicxml --save-json /tmp/out.json
```

Tip: multi-piece books often mix titles and time signatures — use `--pages` per piece instead of dumping an entire volume into one file.

## What it expects

- Printed or scanned sheet music (PDF or PNG/JPEG)
- For guitar scores: treble staff **above**, 6-line **TAB** below when both are present
- Chord symbols, boxed sections, repeats, endings, segno/coda, trills, triplets, slides

When TAB is present, frets are treated as ground truth.

## Environment

| Variable | Purpose |
|----------|---------|
| `OPENAI_API_KEY` or `SHEET2XML_API_KEY` | Required for `--from-pdf` / `--from-images` |
| `OPENAI_BASE_URL` / `SHEET2XML_BASE_URL` | Optional compatible endpoint |
| `SHEET2XML_MODEL` / `OPENAI_MODEL` | Default `gpt-6-astra` |
| `SHEET2XML_REASONING_EFFORT` | Default `high` (`low`…`max`) |

## Commands

```bash
./run --print-schema
./run --from-json score.json -o out.musicxml --mxl
./run --from-pdf book.pdf --pages 15-17 -o out.musicxml --mxl --hint "Em, 4/4"
./run --from-images a.png b.png -o out.musicxml --save-json score.json --model gpt-6-astra
```

Useful flags: `--dpi 220` (PDF), `--batch-size 1` (hardest pages), `--reasoning-effort high`.

## How it works

1. **Render** PDF pages at high DPI (`pypdfium2`).  
2. **Vision** (`gpt-6-astra`, image detail `original`) → editable score JSON, a few pages per call.  
3. **Merge** batches, validate bar durations, emit MusicXML 3.1 (notation + TAB when applicable).  
4. Fix bad bars in JSON, then `--from-json` again.

Always review in MuseScore before performing or sharing. Personal transcription helper — does **not** claim copyright on transcribed works.
