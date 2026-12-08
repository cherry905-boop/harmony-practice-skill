"""Build a clean 4-part SATB MusicXML score from a compact text notation file.

Text format example:
    TITLE: Ex 01 - Soprano Harmonization
    KEY: C
    TIME: 4/4
    S: E5:1 F5:1 G5:1 E5:1 | D5:1 C5:1 B4:1 C5:1
    A: C5:1 C5:1 B4:1 C5:1 | A4:1 G4:1 G4:1 G4:1
    T: G4:1 A4:1 G4:1 G4:1 | F4:1 E4:1 D4:1 E4:1
    B: C3:1 F3:1 G3:1 C3:1 | F3:1 G3:1 G2:1 C3:1

Notes use music21 pitch notation (e.g. C4, F#4, Bb3, R for rest) with optional
:duration in quarter lengths (default 1.0). Barlines '|' are optional visual aids.

Usage:
    python scripts/build_score.py examples/ex01_soprano_fixed.txt --out examples/ex01_soprano_fixed.musicxml
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Dict, List, Tuple

from music21 import clef, key, metadata, meter, note, stream


def parse_text_score(text: str) -> Tuple[Dict[str, str], Dict[str, List[Tuple[str, float]]]]:
    meta: Dict[str, str] = {"TITLE": "Harmony Exercise", "KEY": "C", "TIME": "4/4"}
    voices: Dict[str, List[Tuple[str, float]]] = {"S": [], "A": [], "T": [], "B": []}

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if ":" not in line:
            continue
        head, body = line.split(":", 1)
        head = head.strip().upper()
        body = body.strip()
        if head in ("TITLE", "KEY", "TIME"):
            meta[head] = body
        elif head in voices:
            tokens = body.replace("|", " ").split()
            for tok in tokens:
                if ":" in tok:
                    p_str, dur_str = tok.split(":", 1)
                    dur = float(dur_str)
                else:
                    p_str, dur = tok, 1.0
                voices[head].append((p_str, dur))
    return meta, voices


def build_satb_score(text: str) -> stream.Score:
    meta, voices = parse_text_score(text)
    sc = stream.Score()
    sc.metadata = metadata.Metadata()
    sc.metadata.title = meta["TITLE"]

    key_obj = key.Key(meta["KEY"])
    ts_str = meta["TIME"]

    part_specs = [
        ("S", "Soprano", clef.TrebleClef()),
        ("A", "Alto", clef.TrebleClef()),
        ("T", "Tenor", clef.Treble8vbClef()),
        ("B", "Bass", clef.BassClef()),
    ]

    for v_key, part_name, part_clef in part_specs:
        p = stream.Part(id=part_name)
        p.partName = part_name
        p.insert(0, part_clef)
        p.insert(0, key.Key(key_obj.tonicPitchNameWithCase))
        p.insert(0, meter.TimeSignature(ts_str))

        for p_str, dur in voices[v_key]:
            if p_str.upper() in ("R", "REST"):
                n_obj = note.Rest(quarterLength=dur)
            else:
                n_obj = note.Note(p_str, quarterLength=dur)
            p.append(n_obj)
        p.makeMeasures(inPlace=True)
        sc.insert(0, p)

    return sc


def main() -> int:
    parser = argparse.ArgumentParser(description="Convert compact SATB text notation to MusicXML")
    parser.add_argument("input_txt", help="Input .txt score file")
    parser.add_argument("--out", required=True, help="Output .musicxml file path")
    args = parser.parse_args()

    text = Path(args.input_txt).read_text(encoding="utf-8")
    sc = build_satb_score(text)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    sc.write("musicxml", fp=str(out))
    print(f"MusicXML written to: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
