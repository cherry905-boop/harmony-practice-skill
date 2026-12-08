"""Backtest suite for harmony-practice-skill.

Suite A: 12 synthetic unit tests verifying precision/recall of every rule & piano-staff parsing.
Suite B: Real-world backtest against 20 J.S. Bach 4-part chorales from music21.corpus
         to measure parsing reliability, false-positive patterns, and Roman numeral coverage.
"""

from __future__ import annotations

import json
import sys
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List

from music21 import chord, clef, corpus, key, meter, note, stream

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from build_score import build_satb_score  # noqa: E402
from check_rules import check_score  # noqa: E402

PROFILES = ROOT / "profiles"


def _run_text_case(
    text: str,
    profile_name: str = "03-dominant7.yaml",
    style: str = "textbook-strict",
    key_override: str | None = None,
) -> Dict[str, Any]:
    sc = build_satb_score(text)
    with tempfile.NamedTemporaryFile(suffix=".musicxml", delete=False) as tf:
        tmp_path = Path(tf.name)
    try:
        sc.write("musicxml", fp=str(tmp_path))
        return check_score(
            str(tmp_path),
            profile_path=str(PROFILES / profile_name),
            style_override=style,
            key_override=key_override,
        )
    finally:
        tmp_path.unlink(missing_ok=True)


def _build_piano_2staff_score() -> stream.Score:
    """Build a 2-staff piano grand staff (chordal notation) to test auto voice-splitting."""
    sc = stream.Score()
    rh = stream.Part(id="RH")
    lh = stream.Part(id="LH")
    rh.insert(0, clef.TrebleClef())
    lh.insert(0, clef.BassClef())
    rh.insert(0, key.Key("C"))
    lh.insert(0, key.Key("C"))
    rh.insert(0, meter.TimeSignature("4/4"))
    lh.insert(0, meter.TimeSignature("4/4"))

    # I -> V -> I (clean 2-staff chordal voicing)
    # m1 b1: C3 G3 | E4 C5 -> b2: G2 D3 | G4 B4 -> b3: C3 E3 | G4 C5
    rh_chords = [["E4", "C5"], ["D4", "B4"], ["E4", "C5"]]
    lh_chords = [["C3", "G3"], ["G2", "G3"], ["C3", "G3"]]
    for rc, lc in zip(rh_chords, lh_chords):
        rh.append(chord.Chord(rc, quarterLength=1.0))
        lh.append(chord.Chord(lc, quarterLength=1.0))
    rh.makeMeasures(inPlace=True)
    lh.makeMeasures(inPlace=True)
    sc.insert(0, rh)
    sc.insert(0, lh)
    return sc


def run_suite_a() -> List[Dict[str, Any]]:
    results: List[Dict[str, Any]] = []

    def record(name: str, passed: bool, detail: str, codes: List[str]) -> None:
        results.append({"name": name, "passed": passed, "detail": detail, "codes": codes})

    # 1. Parallel 5th (T-B)
    r = _run_text_case(
        "KEY: C\nS: E5 F5\nA: C5 C5\nT: G4 A4\nB: C3 D3\n",
        "03-dominant7.yaml",
        "textbook-strict",
    )
    codes = [i["code"] for i in r["issues"]]
    record("01_parallel_5th", "PARALLEL_5TH" in codes, "Expect PARALLEL_5TH", codes)

    # 2. Parallel 8ve (S-B)
    r = _run_text_case(
        "KEY: C\nS: C5 D5\nA: G4 A4\nT: E4 F4\nB: C3 D3\n",
        "03-dominant7.yaml",
        "textbook-strict",
    )
    codes = [i["code"] for i in r["issues"]]
    record("02_parallel_8ve", "PARALLEL_8VE" in codes, "Expect PARALLEL_8VE", codes)

    # 3. Contrary 5th (T-B: C3-G3 -> F2-C4)
    r = _run_text_case(
        "KEY: C\nS: E5 F5\nA: C5 A4\nT: G3 C4\nB: C3 F2\n",
        "03-dominant7.yaml",
        "textbook-strict",
    )
    codes = [i["code"] for i in r["issues"]]
    record("03_contrary_5th", "CONTRARY_5TH" in codes, "Expect CONTRARY_5TH", codes)

    # 4a. Hidden 8ve outer with soprano leap (error)
    r = _run_text_case(
        "KEY: C\nS: E5 G5\nA: C5 D5\nT: G4 B4\nB: C3 G3\n",
        "03-dominant7.yaml",
        "textbook-strict",
    )
    codes = [i["code"] for i in r["issues"]]
    record("04a_hidden_8ve_outer_leap", "HIDDEN_5_8_OUTER" in codes, "Expect HIDDEN_5_8_OUTER", codes)

    # 4b. Hidden 8ve outer with soprano step (allowed under soprano-step-only)
    r = _run_text_case(
        "KEY: C\nS: E5 F5\nA: C5 C5\nT: G4 A4\nB: C3 F3\n",
        "03-dominant7.yaml",
        "classical",
    )
    codes = [i["code"] for i in r["issues"]]
    record("04b_hidden_8ve_outer_step_allowed", "HIDDEN_5_8_OUTER" not in codes, "Expect NO HIDDEN_5_8_OUTER", codes)

    # 5. Voice crossing & spacing
    r = _run_text_case(
        "KEY: C\nS: G5\nA: C4\nT: E4\nB: C3\n",
        "03-dominant7.yaml",
        "textbook-strict",
    )
    codes = [i["code"] for i in r["issues"]]
    record(
        "05_crossing_and_spacing",
        "VOICE_CROSSING" in codes and "SPACING" in codes,
        "Expect VOICE_CROSSING & SPACING",
        codes,
    )

    # 6. Augmented 2nd melody (A minor: F4 -> G#4)
    r = _run_text_case(
        "KEY: a\nS: C5 B4\nA: F4 G#4\nT: A3 B3\nB: D3 E3\n",
        "03-dominant7.yaml",
        "textbook-strict",
        key_override="a",
    )
    codes = [i["code"] for i in r["issues"]]
    record("06_augmented_2nd_minor", "AUGMENTED_MELODY" in codes, "Expect AUGMENTED_MELODY", codes)

    # 7. Doubled leading tone & unresolved leading tone in Soprano
    r = _run_text_case(
        "KEY: C\nS: B4 G4\nA: G4 E4\nT: B3 C4\nB: G3 C3\n",
        "03-dominant7.yaml",
        "textbook-strict",
    )
    codes = [i["code"] for i in r["issues"]]
    record(
        "07_leading_tone_double_and_unresolved",
        "DOUBLED_LEADING_TONE" in codes and "UNRESOLVED_LEADING_TONE" in codes,
        "Expect DOUBLED_LEADING_TONE & UNRESOLVED_LEADING_TONE",
        codes,
    )

    # 8. Unresolved chordal 7th (V7: F4 goes UP to G4 instead of down to E4)
    r = _run_text_case(
        "KEY: C\nS: B4 C5\nA: F4 G4\nT: D4 E4\nB: G3 C3\n",
        "03-dominant7.yaml",
        "textbook-strict",
    )
    codes = [i["code"] for i in r["issues"]]
    record("08_unresolved_7th", "UNRESOLVED_7TH" in codes, "Expect UNRESOLVED_7TH", codes)

    # 9a. Invalid 6/4 chord (I -> IV64 -> V without pedal/passing/cadential)
    r = _run_text_case(
        "KEY: C\nS: E5 F5 D5\nA: C5 A4 B4\nT: G4 F4 G4\nB: C3 C3 G2\n",
        "03-dominant7.yaml",
        "textbook-strict",
    )
    codes = [i["code"] for i in r["issues"]]
    record("09a_invalid_64", "INVALID_64_CHORD" in codes, "Expect INVALID_64_CHORD", codes)

    # 9b. Valid pedal 6/4 (I -> IV64 -> I with C3 pedal bass)
    r = _run_text_case(
        "KEY: C\nS: E5 F5 E5\nA: C5 C5 C5\nT: G4 A4 G4\nB: C3 C3 C3\n",
        "03-dominant7.yaml",
        "textbook-strict",
    )
    codes = [i["code"] for i in r["issues"]]
    record("09b_valid_pedal_64", "INVALID_64_CHORD" not in codes, "Expect NO INVALID_64_CHORD", codes)

    # 10. Functional retrogression (V -> IV)
    r = _run_text_case(
        "KEY: C\nS: D5 C5\nA: B4 A4\nT: G4 F4\nB: G3 F3\n",
        "03-dominant7.yaml",
        "textbook-strict",
    )
    codes = [i["code"] for i in r["issues"]]
    record("10_functional_retrogression", "FUNCTIONAL_RETROGRESSION" in codes, "Expect FUNCTIONAL_RETROGRESSION", codes)

    # 11. Scope enforcement (V7 blocked in 01-triads-root)
    r = _run_text_case(
        "KEY: C\nS: B4 C5\nA: F4 E4\nT: D4 C4\nB: G3 C3\n",
        "01-triads-root.yaml",
        "textbook-strict",
    )
    codes = [i["code"] for i in r["issues"]]
    record("11_scope_blocks_V7", "OUT_OF_SCOPE" in codes, "Expect OUT_OF_SCOPE", codes)

    # 12. 2-staff piano grand staff parsing
    piano_sc = _build_piano_2staff_score()
    with tempfile.NamedTemporaryFile(suffix=".musicxml", delete=False) as tf:
        tmp_path = Path(tf.name)
    try:
        piano_sc.write("musicxml", fp=str(tmp_path))
        r = check_score(
            str(tmp_path),
            profile_path=str(PROFILES / "03-dominant7.yaml"),
            style_override="classical",
        )
        codes = [i["code"] for i in r["issues"]]
        record(
            "12_piano_2staff_parsing",
            r["summary"]["slice_count"] == 3 and r["summary"]["error_count"] == 0,
            f"slices={r['summary']['slice_count']}, errors={r['summary']['error_count']}",
            codes,
        )
    finally:
        tmp_path.unlink(missing_ok=True)

    # 13. Minor clean deceptive cadence (i - iv - V - VI): 0 errors, 0 warnings (precision test)
    r = _run_text_case(
        "KEY: a\nS: A4 A4 G#4 A4\nA: E4 F4 E4 C4\nT: C4 D4 B3 A3\nB: A2 D3 E3 F3\n",
        "01-triads-root.yaml",
        "textbook-strict",
        key_override="a",
    )
    codes = [i["code"] for i in r["issues"]]
    record(
        "13_minor_clean_V_to_VI",
        r["summary"]["error_count"] == 0 and r["summary"]["warning_count"] == 0,
        f"Expect 0 errors & 0 warnings (minor VI), got err={r['summary']['error_count']} warn={r['summary']['warning_count']}",
        codes,
    )

    # 14. Minor V -> VI with unresolved leading tone in Soprano (regression test)
    r = _run_text_case(
        "KEY: a\nS: G#4 F4\nA: E4 C4\nT: B3 A3\nB: E3 F3\n",
        "01-triads-root.yaml",
        "textbook-strict",
        key_override="a",
    )
    codes = [i["code"] for i in r["issues"]]
    record(
        "14_minor_V_to_VI_unresolved_LT",
        "UNRESOLVED_LEADING_TONE" in codes,
        "Expect UNRESOLVED_LEADING_TONE on minor V->VI",
        codes,
    )

    # 15. Secondary dominant V/V recognized under 04-secondary-mod
    r = _run_text_case(
        "KEY: C\nS: E5 F#5 G5 G5\nA: C5 C5 B4 C5\nT: G4 A4 G4 E4\nB: C3 D3 G2 C3\n",
        "04-secondary-mod.yaml",
        "classical",
    )
    codes = [i["code"] for i in r["issues"]]
    rns = [p["roman"] for p in r["progression"]]
    record(
        "15_secondary_dominant_V_of_V",
        any("/V" in rn for rn in rns) and "OUT_OF_SCOPE" not in codes,
        f"Expect V/V recognized & in scope, rns={rns}",
        codes,
    )

    # 16. V7 -> V42 -> I6 (7th held across inversion change then resolved down)
    r = _run_text_case(
        "KEY: C\nS: B4 B4 C5\nA: F4 F4 E4\nT: D4 D4 C4\nB: G3 F3 E3\n",
        "03-dominant7.yaml",
        "classical",
    )
    codes = [i["code"] for i in r["issues"]]
    record(
        "16_v7_to_v42_to_i6_clean",
        "UNRESOLVED_7TH" not in codes,
        "Expect NO UNRESOLVED_7TH on V7->V42->I6",
        codes,
    )

    # 17. Idiomatic V43 -> I6 with 7th stepping up (F4 -> G4)
    r = _run_text_case(
        "KEY: C\nS: E5 F5 G5\nA: C5 B4 C5\nT: G4 G4 G4\nB: C3 D3 E3\n",
        "03-dominant7.yaml",
        "classical",
    )
    codes = [i["code"] for i in r["issues"]]
    record(
        "17_v43_to_i6_7th_up_exception",
        "UNRESOLVED_7TH" not in codes,
        "Expect NO UNRESOLVED_7TH on V43->I6",
        codes,
    )

    # 18. Sustained soprano note: 2nd slice beat must be 2.0 (not 1.0)
    r = _run_text_case(
        "KEY: C\nS: E5:2\nA: C5:1 C5:1\nT: G4:1 A4:1\nB: C3:1 A2:1\n",
        "03-dominant7.yaml",
        "classical",
    )
    beats = [p["beat"] for p in r["progression"]]
    record(
        "18_sustained_soprano_beat_calc",
        beats == [1.0, 2.0],
        f"Expect beats=[1.0, 2.0], got={beats}",
        [i["code"] for i in r["issues"]],
    )

    # 19. Stage 2: Passing Tone (PT) on offbeat eighth note -> tagged PT, no false 7th/scope error
    r = _run_text_case(
        "KEY: C\nS: E5:0.5 D5:0.5 C5:1\nA: C5:1 G4:1\nT: G4:1 E4:1\nB: C3:1 C3:1\n",
        "04-secondary-mod.yaml",
        "bach-chorale",
    )
    ncts = [p.get("nct", {}) for p in r["progression"]]
    codes = [i["code"] for i in r["issues"]]
    record(
        "19_nct_passing_tone_clean",
        ncts[1].get("S") == "PT" and "UNRESOLVED_7TH" not in codes and "OUT_OF_SCOPE" not in codes,
        f"Expect PT on slice 1 & no false error, ncts={ncts}",
        codes,
    )

    # 20. Stage 2: Neighbor Tone (NT) on offbeat eighth note -> tagged NT, 0 errors
    r = _run_text_case(
        "KEY: C\nS: E5:0.5 F5:0.5 E5:1\nA: C5:1 C5:1\nT: G4:1 G4:1\nB: C3:1 C3:1\n",
        "04-secondary-mod.yaml",
        "bach-chorale",
    )
    ncts = [p.get("nct", {}) for p in r["progression"]]
    codes = [i["code"] for i in r["issues"]]
    record(
        "20_nct_neighbor_tone_clean",
        ncts[1].get("S") == "NT" and r["summary"]["error_count"] == 0,
        f"Expect NT on slice 1 & 0 errors, ncts={ncts}",
        codes,
    )

    # 21. Stage 2: 4-3 Suspension (SUS) across strong beat -> tagged SUS, no false INVALID_64_CHORD
    r = _run_text_case(
        "KEY: C\nS: C5:1 C5:0.5 B4:0.5 C5:1\nA: E4:1 G4:1 E4:1\nT: G3:1 D4:1 C4:1\nB: C3:1 G2:1 C3:1\n",
        "04-secondary-mod.yaml",
        "bach-chorale",
    )
    ncts = [p.get("nct", {}) for p in r["progression"]]
    codes = [i["code"] for i in r["issues"]]
    record(
        "21_nct_suspension_4_3_clean",
        ncts[1].get("S") == "SUS" and "INVALID_64_CHORD" not in codes,
        f"Expect SUS on slice 1 & no INVALID_64_CHORD, ncts={ncts}",
        codes,
    )

    # 22. Stage 2: Arpeggiated 6/4 allowed in 04-secondary-mod (I -> I64 -> I6)
    r = _run_text_case(
        "KEY: C\nS: E5:1 E5:1 E5:1\nA: C5:1 C5:1 C5:1\nT: G4:1 G4:1 G4:1\nB: C3:1 G2:1 E3:1\n",
        "04-secondary-mod.yaml",
        "classical",
    )
    codes = [i["code"] for i in r["issues"]]
    record(
        "22_arpeggiated_64_allowed",
        "INVALID_64_CHORD" not in codes,
        "Expect arpeggiated 6/4 allowed in 04-secondary-mod",
        codes,
    )

    # 23. Stage 2: Bach inner voice crossing (A-T) downgraded to warning under 05-bach-chorale
    r = _run_text_case(
        "KEY: C\nS: E5:1\nA: G4:1\nT: C5:1\nB: C3:1\n",
        "05-bach-chorale.yaml",
        "bach-chorale",
    )
    vc_issues = [i for i in r["issues"] if i["code"] == "VOICE_CROSSING"]
    record(
        "23_bach_inner_crossing_warn",
        len(vc_issues) == 1 and vc_issues[0]["severity"] == "warning",
        f"Expect VOICE_CROSSING as warning in 05-bach-chorale, got={vc_issues}",
        [i["code"] for i in r["issues"]],
    )

    return results


def run_suite_b(limit: int = 20) -> Dict[str, Any]:
    """Backtest against real J.S. Bach 4-part chorales from music21.corpus."""
    bach_paths = corpus.getComposer("bach")
    four_part_tested = 0
    parse_errors = 0
    total_slices = 0
    unknown_rn_slices = 0
    err_counter: Counter[str] = Counter()
    warn_counter: Counter[str] = Counter()
    per_chorale: List[Dict[str, Any]] = []

    for bp in bach_paths:
        if four_part_tested >= limit:
            break
        name = Path(str(bp)).name
        if not name.startswith("bwv"):
            continue
        try:
            sc = corpus.parse(bp)
            if len(sc.parts) != 4:
                continue
            with tempfile.NamedTemporaryFile(suffix=".musicxml", delete=False) as tf:
                tmp_path = Path(tf.name)
            try:
                sc.write("musicxml", fp=str(tmp_path))
                rep = check_score(
                    str(tmp_path),
                    profile_path=str(PROFILES / "05-bach-chorale.yaml"),
                    style_override="bach-chorale",
                )
            finally:
                tmp_path.unlink(missing_ok=True)

            four_part_tested += 1
            sc_slices = rep["summary"]["slice_count"]
            total_slices += sc_slices
            unknown_rn = sum(1 for p in rep["progression"] if p["roman"] == "?")
            unknown_rn_slices += unknown_rn

            for iss in rep["issues"]:
                if iss["severity"] == "error":
                    err_counter[iss["code"]] += 1
                else:
                    warn_counter[iss["code"]] += 1

            per_chorale.append(
                {
                    "work": name,
                    "key": rep["key"],
                    "slices": sc_slices,
                    "errors": rep["summary"]["error_count"],
                    "warnings": rep["summary"]["warning_count"],
                    "top_errors": Counter(
                        i["code"] for i in rep["issues"] if i["severity"] == "error"
                    ).most_common(3),
                }
            )
        except Exception as exc:
            parse_errors += 1
            per_chorale.append({"work": name, "parse_error": str(exc)})

    return {
        "chorales_tested": four_part_tested,
        "parse_errors": parse_errors,
        "total_slices": total_slices,
        "unknown_rn_slices": unknown_rn_slices,
        "error_counts_by_code": dict(err_counter.most_common()),
        "warning_counts_by_code": dict(warn_counter.most_common()),
        "per_chorale_sample": per_chorale[:10],
    }


def main() -> int:
    print("=== Suite A: Synthetic Unit Tests ===")
    suite_a = run_suite_a()
    passed_a = sum(1 for r in suite_a if r["passed"])
    for r in suite_a:
        mark = "PASS" if r["passed"] else "FAIL"
        print(f"  [{mark}] {r['name']:36s} | {r['detail']} | got={r['codes']}")
    print(f"Suite A Total: {passed_a}/{len(suite_a)} passed\n")

    print("=== Suite B: J.S. Bach 4-Part Chorales Backtest (20 works) ===")
    suite_b = run_suite_b(limit=20)
    print(f"  Chorales tested : {suite_b['chorales_tested']} (parse errors: {suite_b['parse_errors']})")
    print(f"  Total slices    : {suite_b['total_slices']} (unknown RN: {suite_b['unknown_rn_slices']})")
    print(f"  Errors by code  : {suite_b['error_counts_by_code']}")
    print(f"  Warnings by code: {suite_b['warning_counts_by_code']}")

    out_path = ROOT / "tests" / "backtest_report.json"
    out_path.write_text(
        json.dumps({"suite_a": suite_a, "suite_b": suite_b}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"\nFull backtest report saved to: {out_path}")
    return 0 if passed_a == len(suite_a) else 1


if __name__ == "__main__":
    sys.exit(main())
