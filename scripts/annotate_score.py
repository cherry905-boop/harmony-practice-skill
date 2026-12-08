"""Annotate a MusicXML score with red/orange error highlights, issue tags,
and Roman numeral analysis below the bass line.

Usage:
    python scripts/annotate_score.py <input.musicxml> \
        --report <report.json> \
        --out <output_annotated.musicxml>
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List

from harmony_core import VOICES, extract_satb_slices, load_score

COLOR_ERROR = "#D32F2F"    # Red
COLOR_WARNING = "#F57C00"  # Orange


def annotate_score(score_path: str, report_path: str, out_path: str) -> None:
    report = json.loads(Path(report_path).read_text(encoding="utf-8"))
    score = load_score(score_path)
    slices = extract_satb_slices(score)

    # Index slices by rounded offset
    by_offset = {round(sl.offset, 4): sl for sl in slices}

    # 1. Add Roman numeral lyrics (and modulation markers) under Bass note for each slice
    prev_key = report.get("key")
    for prog in report.get("progression", []):
        off = round(float(prog["offset"]), 4)
        sl = by_offset.get(off)
        if sl is None:
            continue
        bass_note = sl.note_objs.get("B")
        if bass_note is not None:
            rn_text = prog.get("roman", "?")
            cur_key = prog.get("local_key")
            if cur_key and prev_key and cur_key != prev_key:
                rn_text = f"[→{cur_key}] {rn_text}"
                prev_key = cur_key
            if not prog.get("in_scope", True):
                rn_text = f"{rn_text}[범위외]"
            bass_note.addLyric(rn_text)

        # Tag detected Non-Chord Tones (PT/NT/SUS/ANT) on their respective voices
        for v, tag in prog.get("nct", {}).items():
            n_obj = sl.note_objs.get(v)
            if n_obj is not None:
                n_obj.addLyric(f"({tag})")

    # 2. Color and tag notes involved in errors/warnings
    # Track highest severity per (offset, voice) so error overrides warning color
    note_tags: Dict[tuple, List[str]] = {}
    note_sev: Dict[tuple, str] = {}

    for iss in report.get("issues", []):
        off = round(float(iss["offset"]), 4)
        sev = iss["severity"]
        label = iss.get("short_label", iss["code"])
        for v in iss.get("voices", []):
            if v not in VOICES:
                continue
            k = (off, v)
            note_tags.setdefault(k, [])
            if label not in note_tags[k]:
                note_tags[k].append(label)
            if note_sev.get(k) != "error":
                note_sev[k] = sev

    for (off, v), tags in note_tags.items():
        sl = by_offset.get(off)
        if sl is None:
            continue
        n_obj = sl.note_objs.get(v)
        if n_obj is None:
            continue
        sev = note_sev[(off, v)]
        n_obj.style.color = COLOR_ERROR if sev == "error" else COLOR_WARNING
        tag_str = ("!" if sev == "error" else "?") + " ".join(tags)
        n_obj.addLyric(tag_str)

    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    score.write("musicxml", fp=str(out))
    print(f"Annotated MusicXML written to: {out}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Annotate MusicXML with harmony check results")
    parser.add_argument("score", help="Input MusicXML/MXL/MIDI file")
    parser.add_argument("--report", required=True, help="JSON report produced by check_rules.py")
    parser.add_argument("--out", required=True, help="Output annotated MusicXML path")
    args = parser.parse_args()

    annotate_score(args.score, args.report, args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
