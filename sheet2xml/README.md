# sheet2xml

Turn guitar **notation + TAB** PDFs/scans (Armik / Toledo-style) into **MusicXML** you can open in MuseScore.

Uses **GPT-6 Astra** by default — currently the strongest general vision model on sheet-music OMR benchmarks — with TAB frets as ground truth. Classical OMR (Audiveris, oemer) is weak on dual notation+TAB guitar books; this pipeline is built for that layout.

## Quick start

```bash
cd sheet2xml
python3 -m pip install -r requirements.txt

export OPENAI_API_KEY=sk-...

# From a PDF (Armik book example — convert one piece at a time)
./run --from-pdf ~/Downloads/Armik_book3.pdf --pages 2 \
  -o ../por-soleares-6.musicxml --mxl \
  --title "Por Soleares #6" --artist "Armik" \
  --save-json /tmp/por-soleares-6.json \
  --hint "3/4 Soleares, picado triplets, standard tuning"

# From screenshots
./run --from-images page1.png page2.png \
  -o ../my-solo.musicxml --mxl \
  --title "My Solo" --artist "Armik" --tempo 176 \
  --save-json /tmp/score.json

# Offline: intermediate JSON → MusicXML (no API key)
./run --from-json examples/toledo-solo.json -o ../out.musicxml --mxl
```

### Armik Guitar Courses Volume 3 (`Armik_book3.pdf`)

| Track | Piece | Typical pages\* |
|------:|-------|-----------------|
| 2 | Por Soleares 6 | after cover |
| 3 | Guitar Solo 10 | … |
| 15 | Toledo – Solo | late in book |

\*Page 1 is the TOC. Use `--pages` for one piece; do **not** dump all 51 pages into one MusicXML (mixed titles / 3/4 vs 4/4).

Keep rendered previews while tuning:

```bash
./run --from-pdf ~/Downloads/Armik_book3.pdf --pages 2 \
  --keep-pages /tmp/armik_p2 --batch-size 1 \
  -o /tmp/out.musicxml --save-json /tmp/out.json
```

## What it expects

- Treble staff **above**, 6-line **TAB** below  
- Chord symbols, boxed sections, repeats, endings, segno/coda, trills, triplets, slides  
- Time signatures **4/4 or 3/4** (common in this catalog)  

TAB frets are treated as ground truth.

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
./run --from-pdf book.pdf --pages 15-17 -o out.musicxml --mxl --hint "Toledo Solo, Em"
./run --from-images a.png b.png -o out.musicxml --save-json score.json --model gpt-6-astra
```

Useful flags: `--dpi 220` (PDF), `--batch-size 1` (hardest pages), `--reasoning-effort high`.

## Technique notes

1. **Render** PDF pages at high DPI (`pypdfium2`).  
2. **Vision** (`gpt-6-astra`, image detail `original`) → editable TAB-centric JSON, **2 pages per call** by default.  
3. **Merge** batches, validate bar durations, emit MusicXML 3.1 (notation + TAB).  
4. Fix bad bars in JSON, then `--from-json` again.

Always review in MuseScore before performing or sharing. Personal transcription helper — does **not** claim copyright on transcribed works.
