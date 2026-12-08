"""Large-scale real-world backtest against Sposobin's Harmony Textbook Exercises (SHTE V1.0).

Tests 193 professionally proofread textbook exercise answers across Chapters 4-23:
- Measures parsing reliability across major/minor keys
- Compares ground-truth key (from filename) vs detect_key()
- Maps chapters to our scope profiles (01-04) and measures precision / false-positive codes
- Compares 4-part SATB ('four/') vs 2-staff piano ('origin/') parsing consistency
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from check_rules import check_score  # noqa: E402

SHTE_DIR = ROOT / "tests" / "external" / "shte_extracted" / "hamony dataset"
PROFILES = ROOT / "profiles"

# Sposobin chapter -> closest scope profile mapping
CHAPTER_PROFILE = {
    4: "01-triads-root.yaml",
    5: "01-triads-root.yaml",
    6: "01-triads-root.yaml",
    7: "02-triads-inversions.yaml",
    8: "02-triads-inversions.yaml",
    9: "02-triads-inversions.yaml",
    10: "02-triads-inversions.yaml",
    11: "02-triads-inversions.yaml",
    12: "02-triads-inversions.yaml",
    13: "03-dominant7.yaml",
    14: "03-dominant7.yaml",
    15: "03-dominant7.yaml",
    16: "03-dominant7.yaml",
    18: "04-secondary-mod.yaml",
    19: "04-secondary-mod.yaml",
    20: "04-secondary-mod.yaml",
    21: "04-secondary-mod.yaml",
    22: "04-secondary-mod.yaml",
    23: "04-secondary-mod.yaml",
}


def parse_key_from_filename(filename: str) -> Optional[str]:
    """Extract music21 key string from SHTE filename like 'ch4-01_a minor.xml' or 'ch4-03_A- major.xml'."""
    m = re.search(r"_([A-Ga-g][#b-]?)\s+(major|minor)", filename)
    if not m:
        return None
    tonic, mode = m.group(1), m.group(2)
    return tonic.lower() if mode == "minor" else tonic.upper()


def run_shte_backtest() -> Dict[str, Any]:
    if not SHTE_DIR.exists():
        raise FileNotFoundError(f"SHTE dataset not found at {SHTE_DIR}")

    total_files = 0
    parse_errors = 0
    zero_error_files = 0
    total_slices = 0
    key_match = 0
    key_checked = 0

    err_counter: Counter[str] = Counter()
    warn_counter: Counter[str] = Counter()
    by_chapter: Dict[str, Dict[str, Any]] = {}
    sample_failures: List[Dict[str, Any]] = []

    chapter_dirs = sorted(
        [d for d in SHTE_DIR.iterdir() if d.is_dir() and d.name.startswith("ch")],
        key=lambda d: int(d.name[2:]),
    )

    for ch_dir in chapter_dirs:
        ch_num = int(ch_dir.name[2:])
        four_dir = ch_dir / "four"
        if not four_dir.exists():
            continue
        profile_name = CHAPTER_PROFILE.get(ch_num, "04-secondary-mod.yaml")
        profile_path = str(PROFILES / profile_name)

        ch_files = sorted(four_dir.glob("*.xml"))
        ch_pass = 0
        ch_err_codes: Counter[str] = Counter()
        ch_slices = 0

        for xml_file in ch_files:
            total_files += 1
            gt_key = parse_key_from_filename(xml_file.name)
            try:
                # 1. Test auto key detection first (without override)
                rep_auto = check_score(
                    str(xml_file),
                    profile_path=profile_path,
                    style_override="classical",
                    key_override=None,
                )
                if gt_key:
                    key_checked += 1
                    # Compare normalized tonic + mode
                    auto_parts = rep_auto["key"].split()
                    auto_tok = (
                        auto_parts[0].lower()
                        if len(auto_parts) > 1 and auto_parts[1] == "minor"
                        else auto_parts[0].upper()
                    )
                    if auto_tok == gt_key:
                        key_match += 1

                # 2. Evaluate rules with ground-truth key (isolating rule accuracy from key detection)
                rep = (
                    check_score(
                        str(xml_file),
                        profile_path=profile_path,
                        style_override="classical",
                        key_override=gt_key,
                    )
                    if gt_key
                    else rep_auto
                )

                sc_slices = rep["summary"]["slice_count"]
                total_slices += sc_slices
                ch_slices += sc_slices

                if rep["summary"]["error_count"] == 0:
                    zero_error_files += 1
                    ch_pass += 1
                else:
                    if len(sample_failures) < 15:
                        sample_failures.append(
                            {
                                "file": f"{ch_dir.name}/{xml_file.name}",
                                "profile": profile_name,
                                "key": rep["key"],
                                "errors": [
                                    f"m{i['measure']}b{i['beat']}:{i['code']}({i['message']})"
                                    for i in rep["issues"]
                                    if i["severity"] == "error"
                                ][:5],
                            }
                        )

                for iss in rep["issues"]:
                    if iss["severity"] == "error":
                        err_counter[iss["code"]] += 1
                        ch_err_codes[iss["code"]] += 1
                    else:
                        warn_counter[iss["code"]] += 1
            except Exception as exc:
                parse_errors += 1
                sample_failures.append({"file": f"{ch_dir.name}/{xml_file.name}", "parse_error": str(exc)})

        by_chapter[ch_dir.name] = {
            "profile": profile_name,
            "files": len(ch_files),
            "zero_error_files": ch_pass,
            "pass_rate_pct": round(100.0 * ch_pass / max(len(ch_files), 1), 1),
            "slices": ch_slices,
            "top_errors": dict(ch_err_codes.most_common(4)),
        }

    # 3. Sample 2-staff piano ('origin/') vs 4-part SATB ('four/') comparison on Ch.4-Ch.8 (25 files)
    origin_tested = 0
    origin_parse_err = 0
    origin_slice_match = 0
    origin_parse_warnings = 0
    for ch_num in (4, 5, 6, 7, 8):
        ch_dir = SHTE_DIR / f"ch{ch_num}"
        origin_dir = ch_dir / "origin"
        four_dir = ch_dir / "four"
        if not (origin_dir.exists() and four_dir.exists()):
            continue
        for xml_file in sorted(origin_dir.glob("*.xml"))[:5]:
            four_peer = four_dir / xml_file.name
            if not four_peer.exists():
                continue
            origin_tested += 1
            gt_key = parse_key_from_filename(xml_file.name)
            try:
                r_orig = check_score(
                    str(xml_file),
                    profile_path=str(PROFILES / CHAPTER_PROFILE[ch_num]),
                    style_override="classical",
                    key_override=gt_key,
                )
                r_four = check_score(
                    str(four_peer),
                    profile_path=str(PROFILES / CHAPTER_PROFILE[ch_num]),
                    style_override="classical",
                    key_override=gt_key,
                )
                if r_orig["summary"]["slice_count"] == r_four["summary"]["slice_count"]:
                    origin_slice_match += 1
                if r_orig.get("parse_warnings"):
                    origin_parse_warnings += 1
            except Exception:
                origin_parse_err += 1

    return {
        "dataset": "Sposobin Harmony Textbook Exercises (SHTE V1.0)",
        "total_files": total_files,
        "parse_errors": parse_errors,
        "total_slices": total_slices,
        "zero_error_files": zero_error_files,
        "zero_error_rate_pct": round(100.0 * zero_error_files / max(total_files, 1), 1),
        "auto_key_accuracy": f"{key_match}/{key_checked} ({round(100.0 * key_match / max(key_checked, 1), 1)}%)",
        "error_counts_by_code": dict(err_counter.most_common()),
        "warning_counts_by_code": dict(warn_counter.most_common()),
        "by_chapter": by_chapter,
        "piano_2staff_comparison": {
            "tested": origin_tested,
            "parse_errors": origin_parse_err,
            "slice_count_match": origin_slice_match,
            "files_with_parse_warnings": origin_parse_warnings,
        },
        "sample_failures": sample_failures,
    }


def main() -> int:
    report = run_shte_backtest()
    print("=== SHTE V1.0 (Sposobin Harmony Textbook) Backtest ===")
    print(f"Files tested      : {report['total_files']} (parse errors: {report['parse_errors']})")
    print(f"Total slices      : {report['total_slices']}")
    print(f"Zero-error files  : {report['zero_error_files']}/{report['total_files']} ({report['zero_error_rate_pct']}%)")
    print(f"Auto key accuracy : {report['auto_key_accuracy']}")
    print(f"Errors by code    : {report['error_counts_by_code']}")
    print(f"Warnings by code  : {report['warning_counts_by_code']}")
    print(f"2-staff piano cmp : {report['piano_2staff_comparison']}")
    print("\n[By Chapter]")
    for ch, info in report["by_chapter"].items():
        print(
            f"  {ch:4s} ({info['profile']:25s}): "
            f"{info['zero_error_files']:2d}/{info['files']:2d} zero-err ({info['pass_rate_pct']:5.1f}%) | "
            f"top_err={info['top_errors']}"
        )

    out_path = ROOT / "tests" / "shte_backtest_report.json"
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nReport saved to: {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
