"""Full-curriculum backtest aligned to Baek Byung-dong's 'Harmony' (백병동 화성학, 수문당).

Covers every practical chapter across Part 1 (Elementary, Ch.2-8) and Part 2 (Advanced, Ch.1-9)
plus references Part 2 Ch.10 (Bach Chorale 20-work corpus).
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from build_score import build_satb_score  # noqa: E402
from check_rules import check_score  # noqa: E402

PROFILES = ROOT / "profiles"


def _eval_case(
    text: str,
    profile_name: str,
    style: str = "classical",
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


BAEK_CASES: List[Dict[str, Any]] = [
    # --- [제1편 초급 화성학] ---
    {
        "chapter": "1편 2장-1: 주3화음 기본위치 (I-IV-V-I)",
        "profile": "01-triads-root.yaml",
        "style": "textbook-strict",
        "key": "C",
        "text": "KEY: C\nS: C5 C5 B4 C5\nA: G4 A4 G4 G4\nT: E4 F4 D4 E4\nB: C3 F2 G2 C3\n",
    },
    {
        "chapter": "1편 2장-2: 3화음 1·2전위 및 종지적 6/4 (I-IV6-I64-V-I)",
        "profile": "02-triads-inversions.yaml",
        "style": "classical",
        "key": "C",
        "text": "KEY: C\nS: E5 F5 E5 D5 C5\nA: C5 C5 C5 B4 C5\nT: G4 F4 G4 G4 E4\nB: C3 A3 G3 G2 C3\n",
    },
    {
        "chapter": "1편 2장-3: 부3화음 및 단조 위종지 (i-iv-V-VI)",
        "profile": "01-triads-root.yaml",
        "style": "textbook-strict",
        "key": "a",
        "text": "KEY: a\nS: A4 A4 G#4 A4\nA: E4 F4 E4 C4\nT: C4 D4 B3 A3\nB: A2 D3 E3 F3\n",
    },
    {
        "chapter": "1편 3장: 속7화음 및 전위 (I-V43-I6-V65-I)",
        "profile": "03-dominant7.yaml",
        "style": "classical",
        "key": "C",
        "text": "KEY: C\nS: E5 F5 G5 F5 E5\nA: C5 B4 C5 D5 C5\nT: G4 G4 G4 G4 G4\nB: C3 D3 E3 B2 C3\n",
    },
    {
        "chapter": "1편 4장: 감7화음과 반감7화음 (i-viio65-i6 in a minor)",
        "profile": "03-dominant7.yaml",
        "style": "classical",
        "key": "a",
        "text": "KEY: a\nS: A4 G#4 A4\nA: E4 F4 E4\nT: C4 D4 C4\nB: A2 B2 C3\n",
    },
    {
        "chapter": "1편 5장: 부7화음 (I-ii65-V7-I)",
        "profile": "04-secondary-mod.yaml",
        "style": "classical",
        "key": "C",
        "text": "KEY: C\nS: E5 D5 D5 C5\nA: C5 C5 B4 C5\nT: G4 A4 F4 E4\nB: C3 F3 G3 C3\n",
    },
    {
        "chapter": "1편 6장: 속9화음 (I-V9(no5)-I)",
        "profile": "06-chromatic-advanced.yaml",
        "style": "classical",
        "key": "C",
        "text": "KEY: C\nS: G4 A4 G4\nA: E4 F4 E4\nT: C4 B3 C4\nB: C3 G2 C3\n",
    },
    {
        "chapter": "1편 7장: 비화성음 (경과음 PT + 4-3 계류음 SUS)",
        "profile": "04-secondary-mod.yaml",
        "style": "bach-chorale",
        "key": "C",
        "text": "KEY: C\nS: E5:0.5 D5:0.5 C5:1 C5:0.5 B4:0.5 C5:1\nA: G4:1 G4:1 G4:1 E4:1\nT: C4:1 E4:1 D4:1 C4:1\nB: C3:1 C3:1 G2:1 C3:1\n",
    },
    {
        "chapter": "1편 8장: 근친조 전조 (C major -> G major via pivot vi=ii)",
        "profile": "04-secondary-mod.yaml",
        "style": "classical",
        "key": "C",
        "text": "KEY: C\nS: E4 E4 F#4 G4\nA: C4 C4 D4 D4\nT: G3 A3 A3 B3\nB: C3 A2 D3 G2\n",
    },
    # --- [제2편 고급 화성학] ---
    {
        "chapter": "2편 1장: 부속화음 (I6-V65/V-V-I)",
        "profile": "04-secondary-mod.yaml",
        "style": "classical",
        "key": "C",
        "text": "KEY: C\nS: E5 D5 D5 C5\nA: C5 C5 B4 C5\nT: G4 A4 G4 E4\nB: E3 F#3 G3 C3\n",
    },
    {
        "chapter": "2편 2장: 부감7화음 (I6-viio7/V-V-I)",
        "profile": "06-chromatic-advanced.yaml",
        "style": "classical",
        "key": "C",
        "text": "KEY: C\nS: G4 A4 G4 G4\nA: E4 E-4 D4 E4\nT: C4 C4 B3 C4\nB: E3 F#3 G3 C3\n",
    },
    {
        "chapter": "2편 3장: 변성화음/차용화음 (I-iv-V-I in C major)",
        "profile": "06-chromatic-advanced.yaml",
        "style": "classical",
        "key": "C",
        "text": "KEY: C\nS: C5 C5 B4 C5\nA: G4 A-4 G4 G4\nT: E4 F4 D4 E4\nB: C3 F2 G2 C3\n",
    },
    {
        "chapter": "2편 4장: 나폴리 6화음 (i-N6-V-i in a minor)",
        "profile": "06-chromatic-advanced.yaml",
        "style": "classical",
        "key": "a",
        "text": "KEY: a\nS: C5 B-4 G#4 A4\nA: A4 F4 E4 E4\nT: E4 D4 B3 C4\nB: A2 D3 E3 A2\n",
    },
    {
        "chapter": "2편 5장: 증6화음 (Ger65 -> i64 -> V -> i in a minor)",
        "profile": "06-chromatic-advanced.yaml",
        "style": "classical",
        "key": "a",
        "text": "KEY: a\nS: E5 D#5 E5 E5 E5\nA: C5 C5 C5 B4 C5\nT: A4 A4 A4 G#4 A4\nB: A2 F3 E3 E2 A2\n",
    },
    {
        "chapter": "2편 6장: 중속화음 (I-V7/V(no5)-V7-I)",
        "profile": "06-chromatic-advanced.yaml",
        "style": "classical",
        "key": "C",
        "text": "KEY: C\nS: E5 D5 D5 C5\nA: C5 C5 B4 C5\nT: G4 F#4 F4 E4\nB: C3 D3 G2 C3\n",
    },
    {
        "chapter": "2편 7장: 변화화음 (I-V+-I 증3화음)",
        "profile": "06-chromatic-advanced.yaml",
        "style": "classical",
        "key": "C",
        "text": "KEY: C\nS: E5 D#5 E5\nA: C5 B4 C5\nT: G4 G4 G4\nB: C3 G2 C3\n",
    },
    {
        "chapter": "2편 8장: 고급전조 (변성화음 경유 C major -> Ab major)",
        "profile": "06-chromatic-advanced.yaml",
        "style": "classical",
        "key": "C",
        "text": "KEY: C\nS: G4 A-4 G4 A-4\nA: E4 F4 D-4 C4\nT: C4 C4 E-4 E-4\nB: C3 F3 E-3 A-2\n",
    },
    {
        "chapter": "2편 9장: 동형진행 (5도권 I-IV6-viio6-iii6-vi-ii6-V-I)",
        "profile": "04-secondary-mod.yaml",
        "style": "bach-chorale",
        "key": "C",
        "text": "KEY: C\nS: E5 F5 D5 E5 C5 D5 B4 C5\nA: C5 C5 B4 B4 A4 A4 G4 G4\nT: G4 A4 F4 G4 E4 F4 D4 E4\nB: C3 A2 D3 G2 A2 F2 G2 C3\n",
    },
]


def main() -> int:
    results: List[Dict[str, Any]] = []
    full_pass = 0
    warn_only = 0
    fail_err = 0

    print("=== Baek Byung-dong 'Harmony' Full-Curriculum Backtest (Ch.1-2 ~ Ch.2-9) ===\n")
    for case in BAEK_CASES:
        rep = _eval_case(
            text=case["text"],
            profile_name=case["profile"],
            style=case["style"],
            key_override=case["key"],
        )
        err_cnt = rep["summary"]["error_count"]
        warn_cnt = rep["summary"]["warning_count"]
        rns = [
            f"{p['roman']}({p['local_key']})" if p.get("local_key") and p["local_key"] != rep["key"] else p["roman"]
            for p in rep["progression"]
        ]
        errs = [f"{i['code']}({i['message']})" for i in rep["issues"] if i["severity"] == "error"]
        warns = [f"{i['code']}({i['message']})" for i in rep["issues"] if i["severity"] == "warning"]

        if err_cnt == 0 and warn_cnt == 0:
            status = "PASS (0 err, 0 warn)"
            full_pass += 1
        elif err_cnt == 0:
            status = f"PARTIAL (0 err, {warn_cnt} warn)"
            warn_only += 1
        else:
            status = f"FAIL ({err_cnt} err, {warn_cnt} warn)"
            fail_err += 1

        print(f"[{status:26s}] {case['chapter']}")
        print(f"    RN: {' -> '.join(rns)}")
        if errs:
            print(f"    ERR : {'; '.join(errs)}")
        if warns:
            print(f"    WARN: {'; '.join(warns)}")

        results.append(
            {
                "chapter": case["chapter"],
                "profile": case["profile"],
                "status": status,
                "rns": rns,
                "errors": errs,
                "warnings": warns,
            }
        )

    print(f"\nSummary: FULL_PASS={full_pass}, WARN_ONLY={warn_only}, FAIL_ERR={fail_err} / Total={len(BAEK_CASES)}")
    out_path = ROOT / "tests" / "baek_curriculum_report.json"
    out_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved report to: {out_path}")
    return 0 if fail_err == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
