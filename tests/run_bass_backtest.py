"""Backtest suite specifically for Given-Bass / Figured-Bass exercises."""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from build_score import build_satb_score  # noqa: E402
from check_rules import check_score  # noqa: E402

PROFILES = ROOT / "profiles"


def _eval(text: str, profile: str, style: str = "classical", key_override: str | None = None) -> Dict[str, Any]:
    sc = build_satb_score(text)
    with tempfile.NamedTemporaryFile(suffix=".musicxml", delete=False) as tf:
        tmp = Path(tf.name)
    try:
        sc.write("musicxml", fp=str(tmp))
        return check_score(str(tmp), str(PROFILES / profile), style_override=style, key_override=key_override)
    finally:
        tmp.unlink(missing_ok=True)


BASS_CASES: List[Dict[str, Any]] = [
    {
        "name": "B01_bass_1_7_1_contrary",
        "desc": "베이스 1-7-1 (I-V6-I) 외성 반진행 정답",
        "profile": "02-triads-inversions.yaml",
        "style": "classical",
        "key": "C",
        "expect_err": 0,
        "text": "KEY: C\nS: C5 D5 E5\nA: G4 G4 G4\nT: E4 D4 C4\nB: C3 B2 C3\n",
    },
    {
        "name": "B02_bass_1_2_3_voice_exchange",
        "desc": "베이스 1-2-3 (I-V64-I6) 경과적 6/4 성부교환 정답",
        "profile": "02-triads-inversions.yaml",
        "style": "classical",
        "key": "C",
        "expect_err": 0,
        "text": "KEY: C\nS: E5 D5 C5\nA: G4 G4 G4\nT: C4 B3 C4\nB: C3 D3 E3\n",
    },
    {
        "name": "B03_bass_4_sharp4_5_chromatic",
        "desc": "반음계 베이스 4-#4-5 (IV-V65/V-V) 부속화음 정답",
        "profile": "04-secondary-mod.yaml",
        "style": "classical",
        "key": "C",
        "expect_err": 0,
        "text": "KEY: C\nS: C5 C5 B4\nA: A4 A4 G4\nT: F4 D4 D4\nB: F3 F#3 G3\n",
    },
    {
        "name": "B04_bass_lamento_phrygian_HC",
        "desc": "단조 라멘토 베이스 1-b7-b6-5 (i-v6-iv6-V) 프리지아 반종지",
        "profile": "05-bach-chorale.yaml",
        "style": "bach-chorale",
        "key": "a",
        "expect_err": 0,
        "text": "KEY: a\nS: C5 B4 D5 E5\nA: E4 E4 A4 G#4\nT: A3 B3 A3 B3\nB: A2 G2 F2 E2\n",
    },
    {
        "name": "B05_bass_5_5_1_cadential_64",
        "desc": "베이스 5-5-1 (I64-V7-I) 종지적 6/4 정답",
        "profile": "03-dominant7.yaml",
        "style": "classical",
        "key": "C",
        "expect_err": 0,
        "text": "KEY: C\nS: E5 D5 C5\nA: C5 B4 C5\nT: G4 F4 E4\nB: G3 G2 C3\n",
    },
    {
        "name": "B06_bass_upper_parallel5_caught",
        "desc": "베이스 4-5 (IV-V) 상3성 병행 5도 오답 검출",
        "profile": "01-triads-root.yaml",
        "style": "textbook-strict",
        "key": "C",
        "expect_err": 1,
        "expect_code": "PARALLEL_5TH",
        "text": "KEY: C\nS: C5 D5\nA: A4 B4\nT: F4 G4\nB: F3 G3\n",
    },
]


def main() -> int:
    print("=== Suite 4: Given-Bass / Figured-Bass Backtest ===")
    passed = 0
    for c in BASS_CASES:
        r = _eval(c["text"], c["profile"], c["style"], c["key"])
        codes = [i["code"] for i in r["issues"] if i["severity"] == "error"]
        if c["expect_err"] == 0:
            ok = len(codes) == 0
        else:
            ok = c["expect_code"] in codes
        passed += int(ok)
        rns = [p["roman"] for p in r["progression"]]
        mark = "PASS" if ok else "FAIL"
        print(f"  [{mark}] {c['name']:32s} | RN={'->'.join(rns):22s} | err={codes}")
    print(f"Bass Suite Total: {passed}/{len(BASS_CASES)} passed")
    return 0 if passed == len(BASS_CASES) else 1


if __name__ == "__main__":
    sys.exit(main())
