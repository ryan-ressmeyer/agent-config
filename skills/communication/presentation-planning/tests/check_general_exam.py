# /// script
# requires-python = ">=3.11"
# ///
"""Read-only regression against the historical General Exam, supplied locally."""

import argparse
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

TIMING = Path(__file__).resolve().parents[1] / "assets" / "tools" / "timing.py"


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("deck", type=Path, help="directory with the original slides.md and script.md")
    args = cli.parse_args()
    output = subprocess.check_output(
        [sys.executable, str(TIMING), "@title..acknowledgments", "--legacy-cues", "--json"],
        cwd=args.deck,
    )
    report = json.loads(output)
    passages = report["passages"]
    actions = Counter(event.get("action") for p in passages for event in p["events"])
    assert (report["slide_count"], len(passages)) == (106, 91)
    assert report["words"] == 6673 and not report["incomplete"]
    assert sum(p["word_count"] * len(p["slide_ids"]) for p in passages) == 8336
    assert actions["fragment"] == 8 and actions["next-slide"] == 15
    assert actions["play"] == 3 and len(report["playback_issues"]) == 6
    print(
        "General Exam passed. 106 slides, 91 passages, 6673 words, 8 fragments, 6 missing triggers."
    )


if __name__ == "__main__":
    main()
