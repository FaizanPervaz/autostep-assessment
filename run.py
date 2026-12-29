"""One command for everything: both tools on their samples, a second business, the tests and the scorecard.

``python run.py``: Python 3.11 or newer, nothing to install, no network. Results are written to out/.
"""

import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STEPS = [
    ("First tool on the sample", ["blockers", "fixtures/t1/business_context.json", "--out", "out/t1"]),
    ("First tool on a second business", ["blockers", "cases/inputs/second_business.json", "--out", "out/t1_second"]),
    ("Second tool on the sample trace", ["sop", "fixtures/t2/activity_trace.json", "--out", "out/t2"]),
    ("Tests", ["unittest", "-q"]),
    ("Case files and scorecard", ["harness", "--out", "out"]),
]


def main():
    failed = []
    started = time.monotonic()
    for title, command in STEPS:
        print(f"\n== {title}: python -m {' '.join(command)}", flush=True)
        done = subprocess.run([sys.executable, "-m", *command], cwd=ROOT, capture_output=True, text=True,
                              encoding="utf-8", errors="replace")
        said = (done.stdout + done.stderr).strip().splitlines()
        print("\n".join(said[-4:]))  # the full results are in out/
        if done.returncode:
            failed.append(title)
    print(f"\n{'FAILED: ' + ', '.join(failed) if failed else 'All steps passed'} "
          f"in {time.monotonic() - started:.1f} s. Read out/t1/t1.md, out/t2/t2.md and out/scorecard.md.")
    return 1 if failed else 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
