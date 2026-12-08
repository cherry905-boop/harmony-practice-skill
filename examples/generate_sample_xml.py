"""Generate sample MusicXML files and run the full check + annotate pipeline."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
EXAMPLES = ROOT / "examples"
PROFILE = ROOT / "profiles" / "03-dominant7.yaml"


def run_cmd(args: list[str]) -> int:
    print(">>", " ".join(args))
    res = subprocess.run([sys.executable, *args], cwd=str(ROOT))
    return res.returncode


def main() -> int:
    # 1. Build MusicXML samples
    run_cmd([
        str(SCRIPTS / "build_score.py"),
        str(EXAMPLES / "ex01_soprano_with_errors.txt"),
        "--out",
        str(EXAMPLES / "ex01_soprano_with_errors.musicxml"),
    ])
    run_cmd([
        str(SCRIPTS / "build_score.py"),
        str(EXAMPLES / "ex01_soprano_fixed.txt"),
        "--out",
        str(EXAMPLES / "ex01_soprano_fixed.musicxml"),
    ])

    # 2. Check & annotate erroneous sample
    print("\n--- Checking Erroneous Sample ---")
    run_cmd([
        str(SCRIPTS / "check_rules.py"),
        str(EXAMPLES / "ex01_soprano_with_errors.musicxml"),
        "--profile",
        str(PROFILE),
        "--style",
        "classical",
        "--json-out",
        str(EXAMPLES / "ex01_errors_report.json"),
    ])
    run_cmd([
        str(SCRIPTS / "annotate_score.py"),
        str(EXAMPLES / "ex01_soprano_with_errors.musicxml"),
        "--report",
        str(EXAMPLES / "ex01_errors_report.json"),
        "--out",
        str(EXAMPLES / "ex01_soprano_annotated.musicxml"),
    ])

    # 3. Self-check fixed sample
    print("\n--- Checking Classical Fixed Sample ---")
    rc = run_cmd([
        str(SCRIPTS / "check_rules.py"),
        str(EXAMPLES / "ex01_soprano_fixed.musicxml"),
        "--profile",
        str(PROFILE),
        "--style",
        "classical",
        "--json-out",
        str(EXAMPLES / "ex01_fixed_report.json"),
    ])
    return rc


if __name__ == "__main__":
    sys.exit(main())
