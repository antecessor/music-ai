"""Emit MuseScore-friendly MusicXML 3.1 (notation + guitar TAB) from score JSON."""

from __future__ import annotations

from fractions import Fraction as F
from typing import Any
from xml.sax.saxutils import escape

from .schema import parse_ql

OPEN = {6: ("E", 3), 5: ("A", 3), 4: ("D", 4), 3: ("G", 4), 2: ("B", 4), 1: ("E", 5)}
STEP_INDEX = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
INDEX_STEP = {
    0: ("C", 0),
    1: ("C", 1),
    2: ("D", 0),
    3: ("D", 1),
    4: ("E", 0),
    5: ("F", 0),
    6: ("F", 1),
    7: ("G", 0),
    8: ("G", 1),
    9: ("A", 0),
    10: ("A", 1),
    11: ("B", 0),
}
DIVISIONS = 12


def fret_to_pitch(string: int, fret: int) -> tuple[str, int, int]:
    step, octv = OPEN[string]
    pc = (STEP_INDEX[step] + fret) % 12
    oct_add = (STEP_INDEX[step] + fret) // 12
    st, alt = INDEX_STEP[pc]
    return st, alt, octv + oct_add


def ql_to_type(ql: F) -> tuple[str, int, int | None]:
    ql = F(ql)
    if ql == F(2, 3):
        return "quarter", 0, 3
    if ql == F(1, 3):
        return "eighth", 0, 3
    if ql == F(1, 6):
        return "16th", 0, 3
    table = [
        (F(4), "whole", 0),
        (F(3), "half", 1),
        (F(2), "half", 0),
        (F(3, 2), "quarter", 1),
        (F(1), "quarter", 0),
        (F(3, 4), "eighth", 1),
        (F(1, 2), "eighth", 0),
        (F(3, 8), "16th", 1),
        (F(1, 4), "16th", 0),
        (F(1, 8), "32nd", 0),
    ]
    for val, typ, dots in table:
        if ql == val:
            return typ, dots, None
    return "quarter", 0, None


def ql_to_duration(ql: F) -> int:
    return int(F(ql) * DIVISIONS)


def parse_flags(fstr: str) -> set[str]:
    return {x for x in (fstr or "").replace(" ", "").split(",") if x}


def harmony_xml(chord: str) -> str:
    if not chord:
        return ""
    root = chord[0]
    rest = chord[1:]
    alter = 0
    if rest.startswith("b"):
        alter = -1
        rest = rest[1:]
    elif rest.startswith("#"):
        alter = 1
        rest = rest[1:]
    degrees = ""
    kind_map = {
        "min": ("minor",),
        "min7": ("minor-seventh",),
        "min9": ("minor-ninth",),
        "maj7": ("major-seventh",),
        "maj7b5": ("major-seventh",),
        "7": ("dominant",),
        "": ("major",),
    }
    if rest == "maj7b5":
        kind = "major-seventh"
        degrees = """
      <degree>
        <degree-value>5</degree-value>
        <degree-alter>-1</degree-alter>
        <degree-type>alter</degree-type>
      </degree>"""
    else:
        kind = kind_map.get(rest, ("other",))[0]
    alt_xml = f"\n      <root-alter>{alter}</root-alter>" if alter else ""
    return f"""    <harmony>
      <root>
        <root-step>{root}</root-step>{alt_xml}
      </root>
      <kind text="{escape(chord)}">{kind}</kind>{degrees}
    </harmony>
"""


def note_xml(
    string: int,
    fret: int,
    ql: F,
    *,
    is_chord: bool,
    staff: int,
    flags: set[str],
    is_rest: bool = False,
) -> str:
    dur = ql_to_duration(ql)
    typ, dots, trip = ql_to_type(ql)
    parts: list[str] = ["    <note>"]
    if is_chord:
        parts.append("      <chord/>")
    if is_rest:
        parts.append("      <rest/>")
    else:
        step, alt, octv = fret_to_pitch(string, fret)
        parts.append("      <pitch>")
        parts.append(f"        <step>{step}</step>")
        if alt:
            parts.append(f"        <alter>{alt}</alter>")
        parts.append(f"        <octave>{octv}</octave>")
        parts.append("      </pitch>")
    parts.append(f"      <duration>{dur}</duration>")
    if "ts" in flags and not is_chord:
        parts.append('      <tie type="start"/>')
    if "te" in flags and not is_chord:
        parts.append('      <tie type="stop"/>')
    parts.append("      <voice>1</voice>")
    parts.append(f"      <type>{typ}</type>")
    for _ in range(dots):
        parts.append("      <dot/>")
    if not is_rest and not is_chord:
        step, alt, _ = fret_to_pitch(string, fret)
        if alt == 1 and step != "F":
            parts.append("      <accidental>sharp</accidental>")
        elif alt == -1:
            parts.append("      <accidental>flat</accidental>")
    if trip:
        parts.append("      <time-modification>")
        parts.append(f"        <actual-notes>{trip}</actual-notes>")
        parts.append("        <normal-notes>2</normal-notes>")
        parts.append("      </time-modification>")
    parts.append(f"      <staff>{staff}</staff>")
    if "x" in flags and not is_rest and not is_chord:
        parts.append("      <notehead>x</notehead>")
    notat: list[str] = []
    if "ts" in flags and not is_chord:
        notat.append('        <tied type="start"/>')
    if "te" in flags and not is_chord:
        notat.append('        <tied type="stop"/>')
    if "sl" in flags and not is_chord:
        # destination of a slide into this note (paired with start on previous event)
        notat.append('        <slide type="stop" number="1"/>')
    if "sl_start" in flags and not is_chord:
        notat.append('        <slide type="start" number="1"/>')
    if "tr" in flags and not is_chord and staff == 1:
        notat.append("        <ornaments>\n          <trill-mark/>\n        </ornaments>")
    if staff == 2 and not is_rest:
        notat.append("        <technical>")
        notat.append(f"          <string>{string}</string>")
        notat.append(f"          <fret>{fret}</fret>")
        notat.append("        </technical>")
    if notat:
        parts.append("      <notations>")
        parts.extend(notat)
        parts.append("      </notations>")
    parts.append("    </note>")
    return "\n".join(parts)


def emit_event_notes(frets: list, ql: F, flags: set[str], staff: int, is_rest: bool) -> list[str]:
    if is_rest:
        return [note_xml(1, 0, ql, is_chord=False, staff=staff, flags=set(), is_rest=True)]
    pairs = [(int(s), int(f)) for s, f in frets]
    ordered = sorted(
        pairs,
        key=lambda sf: fret_to_pitch(sf[0], sf[1])[2] * 12
        + STEP_INDEX[fret_to_pitch(sf[0], sf[1])[0]]
        + fret_to_pitch(sf[0], sf[1])[1],
    )
    out = []
    for i, (s, fr) in enumerate(ordered):
        out.append(
            note_xml(
                s,
                fr,
                ql,
                is_chord=(i > 0),
                staff=staff,
                flags=flags if i == 0 else set(),
            )
        )
    return out


def _marks_for(score: dict[str, Any], mnum: int) -> set[str]:
    raw = (score.get("marks") or {}).get(str(mnum)) or (score.get("marks") or {}).get(mnum) or []
    return set(raw)


def measure_directions(score: dict[str, Any], mnum: int) -> list[str]:
    marks = _marks_for(score, mnum)
    dirs: list[str] = []
    for m in sorted(marks):
        if m.startswith("boxed:"):
            label = m.split(":", 1)[1]
            dirs.append(
                f'''    <direction placement="above">
      <direction-type>
        <rehearsal enclosure="square" default-y="40">{escape(label)}</rehearsal>
      </direction-type>
    </direction>'''
            )
    if "segno" in marks:
        dirs.append(
            '''    <direction placement="above">
      <direction-type>
        <segno/>
      </direction-type>
      <sound segno="segno"/>
    </direction>'''
        )
    if "to_coda" in marks:
        dirs.append(
            '''    <direction placement="above">
      <direction-type>
        <words>To Coda</words>
      </direction-type>
      <sound tocoda="coda"/>
    </direction>'''
        )
        dirs.append(
            '''    <direction placement="above">
      <direction-type>
        <coda/>
      </direction-type>
    </direction>'''
        )
    if "ds_al_coda" in marks:
        dirs.append(
            '''    <direction placement="above">
      <direction-type>
        <words>D.S. al Coda</words>
      </direction-type>
      <sound dalsegno="segno"/>
    </direction>'''
        )
    if "coda" in marks:
        dirs.append(
            '''    <direction placement="above">
      <direction-type>
        <coda/>
      </direction-type>
      <sound coda="coda"/>
    </direction>'''
        )
    return dirs


def emit_staff(
    events: list,
    staff: int,
    *,
    slide_start_at: set[int] | None = None,
    open_slide_into_first: bool = False,
) -> list[str]:
    roles: list[str | None] = [None] * len(events)
    i = 0
    while i < len(events):
        if "trip" in parse_flags(events[i][3]):
            j = i
            while j < len(events) and "trip" in parse_flags(events[j][3]):
                j += 1
            if j - i == 1:
                roles[i] = "both"
            else:
                roles[i] = "start"
                roles[j - 1] = "stop"
            i = j
        else:
            i += 1

    # Pair slide destinations ("sl") with a start on the previous sounding note
    starts = set(slide_start_at or ())
    for idx, ev in enumerate(events):
        if "sl" in parse_flags(ev[3]) and ev[0] == "n":
            prev = idx - 1
            while prev >= 0 and events[prev][0] != "n":
                prev -= 1
            if prev >= 0:
                starts.add(prev)

    out: list[str] = []
    for idx, (kind, frets, ql, fstr) in enumerate(events):
        flags = parse_flags(fstr)
        if idx in starts:
            flags = set(flags) | {"sl_start"}
        # Cross-bar slide: previous measure already emitted start; still stop here
        if open_slide_into_first and idx == 0 and "sl" in flags:
            flags = set(flags)  # keep sl → stop
        ql_f = parse_ql(ql)
        notes = emit_event_notes(frets, ql_f, flags, staff, kind == "r")
        role = roles[idx]
        if role and notes:
            extras = []
            if role in ("start", "both"):
                extras.append('        <tuplet type="start" number="1"/>')
            if role in ("stop", "both"):
                extras.append('        <tuplet type="stop" number="1"/>')
            block = "\n".join(extras)
            if "</notations>" in notes[0]:
                notes[0] = notes[0].replace("</notations>", f"{block}\n      </notations>")
            else:
                notes[0] = notes[0].replace(
                    "    </note>",
                    f"      <notations>\n{block}\n      </notations>\n    </note>",
                )
        out.extend(notes)
    return out


def _last_note_index(events: list) -> int | None:
    for i in range(len(events) - 1, -1, -1):
        if events[i][0] == "n":
            return i
    return None


def _first_event_is_slide(events: list) -> bool:
    return bool(events) and events[0][0] == "n" and "sl" in parse_flags(events[0][3])


def build_measure(
    score: dict[str, Any],
    mnum: int,
    *,
    first: bool,
    last: bool,
    slide_start_at: set[int] | None = None,
    open_slide_into_first: bool = False,
) -> str:
    mdata = score["measures"][str(mnum)]
    chord = mdata.get("chord") or ""
    events = mdata["events"]
    marks = _marks_for(score, mnum)
    lines: list[str] = [f'  <measure number="{mnum}">']

    beats = int(score.get("beats") or 4)
    beat_type = int(score.get("beat_type") or 4)
    fifths = int(score.get("key_fifths") or 0)
    mode = score.get("mode") or "major"
    tempo = int(score.get("tempo") or 120)
    tempo_unit = score.get("tempo_unit") or "quarter"

    if first:
        beat_unit = "quarter"
        metronome_extra = ""
        if tempo_unit == "dotted-quarter":
            metronome_extra = "\n          <beat-unit-dot/>"
        lines.append(
            f"""    <attributes>
      <divisions>{DIVISIONS}</divisions>
      <key>
        <fifths>{fifths}</fifths>
        <mode>{mode}</mode>
      </key>
      <time>
        <beats>{beats}</beats>
        <beat-type>{beat_type}</beat-type>
      </time>
      <staves>2</staves>
      <clef number="1">
        <sign>G</sign>
        <line>2</line>
      </clef>
      <clef number="2">
        <sign>TAB</sign>
        <line>5</line>
      </clef>
      <staff-details number="2">
        <staff-lines>6</staff-lines>
        <staff-tuning line="1">
          <tuning-step>E</tuning-step>
          <tuning-octave>5</tuning-octave>
        </staff-tuning>
        <staff-tuning line="2">
          <tuning-step>B</tuning-step>
          <tuning-octave>4</tuning-octave>
        </staff-tuning>
        <staff-tuning line="3">
          <tuning-step>G</tuning-step>
          <tuning-octave>4</tuning-octave>
        </staff-tuning>
        <staff-tuning line="4">
          <tuning-step>D</tuning-step>
          <tuning-octave>4</tuning-octave>
        </staff-tuning>
        <staff-tuning line="5">
          <tuning-step>A</tuning-step>
          <tuning-octave>3</tuning-octave>
        </staff-tuning>
        <staff-tuning line="6">
          <tuning-step>E</tuning-step>
          <tuning-octave>3</tuning-octave>
        </staff-tuning>
      </staff-details>
    </attributes>
    <direction placement="above">
      <direction-type>
        <metronome parentheses="no">
          <beat-unit>{beat_unit}</beat-unit>{metronome_extra}
          <per-minute>{tempo}</per-minute>
        </metronome>
      </direction-type>
      <sound tempo="{tempo}"/>
    </direction>"""
        )

    if "start_repeat" in marks:
        lines.append(
            '''    <barline location="left">
      <bar-style>heavy-light</bar-style>
      <repeat direction="forward"/>
    </barline>'''
        )

    ending_num = None
    for m in marks:
        if m.startswith("ending:"):
            ending_num = m.split(":", 1)[1]
            lines.append(
                f'''    <barline location="left">
      <ending number="{ending_num}" type="start"/>
    </barline>'''
            )

    lines.extend(measure_directions(score, mnum))
    if chord:
        lines.append(harmony_xml(chord).rstrip("\n"))

    lines.extend(
        emit_staff(
            events,
            1,
            slide_start_at=slide_start_at,
            open_slide_into_first=open_slide_into_first,
        )
    )
    lines.append(f"    <backup>\n      <duration>{beats * DIVISIONS}</duration>\n    </backup>")
    lines.extend(
        emit_staff(
            events,
            2,
            slide_start_at=slide_start_at,
            open_slide_into_first=open_slide_into_first,
        )
    )

    if "end_repeat" in marks:
        end_xml = f'\n      <ending number="{ending_num}" type="stop"/>' if ending_num else ""
        lines.append(
            f'''    <barline location="right">
      <bar-style>light-heavy</bar-style>{end_xml}
      <repeat direction="backward"/>
    </barline>'''
        )
    elif ending_num and "end_repeat" not in marks:
        lines.append(
            f'''    <barline location="right">
      <bar-style>regular</bar-style>
      <ending number="{ending_num}" type="stop"/>
    </barline>'''
        )
    elif last:
        lines.append(
            '''    <barline location="right">
      <bar-style>light-heavy</bar-style>
    </barline>'''
        )
    elif "double_bar" in marks:
        lines.append(
            '''    <barline location="right">
      <bar-style>light-light</bar-style>
    </barline>'''
        )

    lines.append("  </measure>")
    return "\n".join(lines)


def build_score_xml(score: dict[str, Any]) -> str:
    title = score.get("title") or "Untitled"
    artist = score.get("artist") or ""
    album = score.get("album") or ""
    mnums = sorted(int(k) for k in score["measures"])
    if not mnums:
        raise ValueError("no measures")

    subtitle = f"From the Album: {album}" if album else ""
    header = f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE score-partwise PUBLIC
  "-//Recordare//DTD MusicXML 3.1 Partwise//EN"
  "http://www.musicxml.org/dtds/partwise.dtd">
<score-partwise version="3.1">
  <work>
    <work-title>{escape(title)}</work-title>
  </work>
  <identification>
    <creator type="composer">{escape(artist)}</creator>
    <creator type="lyricist">{escape(subtitle)}</creator>
    <rights>Personal transcription from user scan — not a claim of copyright ownership.</rights>
    <encoding>
      <software>sheet2xml</software>
      <encoding-description>Guitar notation+TAB screenshot transcription to MusicXML.</encoding-description>
    </encoding>
  </identification>
  <credit page="1">
    <credit-type>title</credit-type>
    <credit-words default-x="600" default-y="1400" justify="center" valign="top" font-size="22">{escape(title)}</credit-words>
  </credit>
  <credit page="1">
    <credit-type>subtitle</credit-type>
    <credit-words default-x="600" default-y="1340" justify="center" valign="top" font-size="12">{escape(subtitle)}</credit-words>
  </credit>
  <credit page="1">
    <credit-type>composer</credit-type>
    <credit-words default-x="1100" default-y="1340" justify="right" valign="top" font-size="12">{escape(artist)}</credit-words>
  </credit>
  <part-list>
    <score-part id="P1">
      <part-name>Guitar</part-name>
      <part-abbreviation>Guit.</part-abbreviation>
      <score-instrument id="P1-I1">
        <instrument-name>Acoustic Guitar (nylon)</instrument-name>
      </score-instrument>
      <midi-instrument id="P1-I1">
        <midi-channel>1</midi-channel>
        <midi-program>25</midi-program>
        <volume>80</volume>
        <pan>0</pan>
      </midi-instrument>
    </score-part>
  </part-list>
  <part id="P1">
'''
    parts: list[str] = []
    for i, m in enumerate(mnums):
        events = score["measures"][str(m)]["events"]
        slide_starts: set[int] = set()
        open_slide = False
        # If next measure begins with a slide, start it on this measure's last note
        if i + 1 < len(mnums):
            nxt = score["measures"][str(mnums[i + 1])]["events"]
            if _first_event_is_slide(nxt):
                last_i = _last_note_index(events)
                if last_i is not None:
                    slide_starts.add(last_i)
        if _first_event_is_slide(events) and i > 0:
            open_slide = True
        parts.append(
            build_measure(
                score,
                m,
                first=(m == mnums[0]),
                last=(m == mnums[-1]),
                slide_start_at=slide_starts or None,
                open_slide_into_first=open_slide,
            )
        )
    body = "\n".join(parts)
    return header + body + "\n  </part>\n</score-partwise>\n"


def write_mxl(musicxml_text: str, mxl_path: str) -> None:
    import zipfile
    from pathlib import Path

    container = """<?xml version="1.0" encoding="UTF-8"?>
<container>
  <rootfiles>
    <rootfile full-path="score.musicxml" media-type="application/vnd.recordare.musicxml+xml"/>
  </rootfiles>
</container>
"""
    path = Path(mxl_path)
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("META-INF/container.xml", container)
        z.writestr("score.musicxml", musicxml_text)
