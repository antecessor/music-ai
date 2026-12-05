"""Intermediate score JSON schema used between vision OCR and MusicXML export.

Event form (per measure):
  ["n"|"r", [[string, fret], ...], quarter_length, "flags"]

string: 1 = high E … 6 = low E (standard tuning, written guitar pitch)
quarter_length: 4 = whole, 2 = half, 1 = quarter, 0.5 = eighth, 0.25 = 16th,
                1.5 = dotted quarter, 2/3 ≈ 0.666… = quarter-note triplet member
flags (comma-separated): tr, ts, te, trip, sl, x
  tr=trill  ts=tie start  te=tie stop  trip=triplet member  sl=slide into note
  x=muted / dead / X notehead
"""

from __future__ import annotations

from fractions import Fraction
from typing import Any

EXAMPLE = {
    "title": "Example Piece",
    "artist": "Artist",
    "album": "Album",
    "tempo": 120,
    "tempo_unit": "quarter",  # or "dotted-quarter"
    "key_fifths": 1,  # Em / G: 1 sharp
    "mode": "minor",
    "beats": 4,
    "beat_type": 4,
    "marks": {
        "1": ["boxed:1", "start_repeat"],
        "4": ["ending:1", "end_repeat"],
        "5": ["ending:2"],
        "6": ["boxed:2", "segno", "start_repeat"],
    },
    "measures": {
        "1": {
            "chord": "Emin9",
            "events": [
                ["n", [[6, 0]], 1, ""],
                ["n", [[5, 2]], 0.5, ""],
                ["n", [[4, 4]], 1, ""],
                ["n", [[3, 5]], 1, ""],
                ["n", [[3, 4]], 0.5, "ts"],
            ],
        }
    },
}

DEFAULT_MODEL = "gpt-6-astra"


def parse_ql(value: Any) -> Fraction:
    if isinstance(value, Fraction):
        return value
    if isinstance(value, (int, float)):
        return Fraction(value).limit_denominator(24)
    if isinstance(value, str):
        if "/" in value:
            a, b = value.split("/", 1)
            return Fraction(int(a), int(b))
        return Fraction(value).limit_denominator(24)
    raise TypeError(f"bad quarter_length: {value!r}")


def normalize_score(data: dict[str, Any]) -> dict[str, Any]:
    """Validate lightly and normalize measure keys / durations."""
    out = dict(data)
    measures_in = out.get("measures") or {}
    measures: dict[int, dict[str, Any]] = {}
    for k, v in measures_in.items():
        mnum = int(k)
        events = []
        total = Fraction(0)
        for ev in v.get("events") or []:
            if len(ev) != 4:
                raise ValueError(f"m{mnum}: event must be [kind, frets, ql, flags], got {ev!r}")
            kind, frets, ql, flags = ev
            ql_f = parse_ql(ql)
            if kind not in ("n", "r"):
                raise ValueError(f"m{mnum}: kind must be n|r, got {kind!r}")
            if kind == "n" and not frets:
                raise ValueError(f"m{mnum}: note event needs frets")
            events.append([kind, frets, float(ql_f) if ql_f.denominator <= 8 else str(ql_f), flags or ""])
            total += ql_f
        beats = int(out.get("beats") or 4)
        if total != beats:
            # keep but warn via annotation
            v = dict(v)
            v["_duration_warning"] = f"sum={total} expected={beats}"
        v = dict(v)
        v["events"] = events
        measures[mnum] = v
    out["measures"] = {str(k): measures[k] for k in sorted(measures)}
    out.setdefault("tempo", 120)
    out.setdefault("tempo_unit", "quarter")
    out.setdefault("key_fifths", 0)
    out.setdefault("mode", "major")
    out.setdefault("beats", 4)
    out.setdefault("beat_type", 4)
    out.setdefault("marks", {})
    out.setdefault("title", "Untitled")
    out.setdefault("artist", "")
    out.setdefault("album", "")
    return out


def merge_scores(parts: list[dict[str, Any]]) -> dict[str, Any]:
    """Merge page/batch transcriptions into one score.

    Keeps metadata from the first non-empty part. Remaps later measure numbers
    so they continue after the previous batch's highest measure (when the model
    restarts at 1 or overlaps).
    """
    if not parts:
        raise ValueError("no score parts to merge")
    base = normalize_score(parts[0])
    all_measures: dict[int, dict[str, Any]] = {
        int(k): v for k, v in base["measures"].items()
    }
    all_marks: dict[str, list] = {
        str(k): list(v) for k, v in (base.get("marks") or {}).items()
    }
    next_num = (max(all_measures) + 1) if all_measures else 1

    for part in parts[1:]:
        part = normalize_score(part)
        # Prefer richer metadata when the first chunk was cover/TOC-ish
        if (not base.get("title") or base.get("title") in ("Untitled", "")) and part.get("title"):
            base["title"] = part["title"]
        if not base.get("artist") and part.get("artist"):
            base["artist"] = part["artist"]
        if not base.get("album") and part.get("album"):
            base["album"] = part["album"]
        if part.get("tempo") and (not base.get("tempo") or base.get("tempo") == 120):
            base["tempo"] = part["tempo"]
            base["tempo_unit"] = part.get("tempo_unit") or base.get("tempo_unit")
        if "key_fifths" in part:
            # first musical page wins for key/time if base had defaults only
            if not all_measures:
                base["key_fifths"] = part.get("key_fifths", base["key_fifths"])
                base["mode"] = part.get("mode", base["mode"])
                base["beats"] = part.get("beats", base["beats"])
                base["beat_type"] = part.get("beat_type", base["beat_type"])

        src_nums = sorted(int(k) for k in part["measures"])
        if not src_nums:
            continue
        # If this batch continues global numbering (>= next_num or overlapping
        # near the end), keep numbers; otherwise shift so we append.
        if src_nums[0] >= next_num or (
            src_nums[0] > 1 and any(n in all_measures for n in src_nums)
        ):
            offset = 0
            # overwrite overlaps with later (usually better) read of same bar
        elif src_nums[0] == next_num:
            offset = 0
        else:
            offset = next_num - src_nums[0]

        for src in src_nums:
            dest = src + offset
            all_measures[dest] = part["measures"][str(src)]
            src_marks = (part.get("marks") or {}).get(str(src))
            if src_marks:
                all_marks[str(dest)] = list(src_marks)

        next_num = max(all_measures) + 1

    base["measures"] = {str(k): all_measures[k] for k in sorted(all_measures)}
    base["marks"] = {k: all_marks[k] for k in sorted(all_marks, key=lambda x: int(x))}
    return normalize_score(base)


VISION_SYSTEM_PROMPT = """You are an expert music transcriptionist for printed and scanned sheet music (books, PDFs, phone photos, screenshots).
You read pages that may show STANDARD NOTATION alone or STANDARD NOTATION above with 6-line guitar TAB below (scans may be skewed or noisy).
When TAB is present, TAB frets are ground truth. String 1 = high E (top TAB line), string 6 = low E (bottom).
Written guitar pitch: open 6=E3, 5=A3, 4=D4, 3=G4, 2=B4, 1=E5.
When only standard notation is visible, infer pitches from the staff and encode frets on standard tuning when a plausible fingering exists; otherwise omit that note rather than invent TAB.

Return ONLY valid JSON matching this schema (no markdown fences):
{
  "title": str,
  "artist": str,
  "album": str,
  "tempo": int,
  "tempo_unit": "quarter" | "dotted-quarter",
  "key_fifths": int,
  "mode": "major" | "minor",
  "beats": int,
  "beat_type": int,
  "marks": { "<measureNumber>": ["boxed:1", "start_repeat", "end_repeat", "ending:1", "ending:2", "segno", "coda", "to_coda", "ds_al_coda", "double_bar"] },
  "measures": {
    "<measureNumber>": {
      "chord": "Emin9" | "" ,
      "events": [ ["n"|"r", [[string,fret],...], quarter_length, "flags"] ]
    }
  }
}

Rules:
- Read the printed time signature (e.g. 4/4 → beats=4 beat_type=4; 3/4 → beats=3 beat_type=4; 6/8 → beats=6 beat_type=8). Set beats/beat_type accordingly.
- Each measure's event quarter_lengths MUST sum to the measure length in quarter notes (e.g. 4 in 4/4, 3 in 3/4, 3 in 6/8).
- Triplets that fill 2 beats use three events of 2/3 each with flag "trip". Eighth-note triplets use three events of 1/3 with "trip".
- Prefer TAB frets over ambiguous noteheads when both are present. Stacked frets = one chord event.
- Preserve trills (tr), ties (ts/te), slides (sl), muted/X heads (x), repeats, endings, segno/coda, boxed section numbers, chord symbols.
- Ignore cover pages, tables of contents, copyright footers, and scanner watermarks — only transcribe musical systems.
- If a page is partial, only include measures visible on the provided images; continue numbering across pages when measure numbers are printed; otherwise number sequentially from the hint.
- Do not invent notes. If a system is unreadable, omit that measure rather than guessing.
"""
