"""One command for everything: both tools on their samples, a second business, the tests and the scorecard.

``python run.py``: Python 3.11 or newer, nothing to install, no network. Results are written to out/.
"""

import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STEPS = [
    ("First tool on the sample", ["blockers", "fixtures/t1/business_context.json", "--out", "out/t1"]),
    ("First tool on a second business", ["blockers", "cases/inputs/second_business.json", "--out", "out/t1_second"]),
    ("Verify on made-up after-data",
     ["blockers", "verify", "fixtures/verify/before.json", "fixtures/verify/after.json", "--out", "out/verify"]),
    ("Second tool on the sample trace", ["sop", "fixtures/t2/activity_trace.json", "--out", "out/t2"]),
    ("Second tool on five public demonstrations",
     ["sop", "fixtures/t2/wonderbread", "--out", "out/t2", "--name", "t2_wonderbread"]),
    ("Tests", ["unittest", "-q"]),
    ("Case files and scorecard", ["harness", "--out", "out"]),
    ("Scenarios, a fixed mix (all of them: python -m harness.scenarios)",
     ["harness.scenarios", "--mix", "--out", "out/scenarios"]),
]


def main():
    failed = []
    started = time.monotonic()
    for title, command in STEPS:
        print(f"\n== {title}: python -m {' '.join(command)}", flush=True)
        done = subprocess.run([sys.executable, "-m", *command], cwd=ROOT, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", env=os.environ | {"PYTHONIOENCODING": "utf-8"})
        said = (done.stdout + done.stderr).strip().splitlines()
        # The first tool prints its page: the decision stands at the top. The others end with their result.
        shown = [line for line in said if line.strip()][:5] if command[0] == "blockers" else said[-4:]
        if command[0] == "harness.scenarios":
            shown = said  # the counts are the result, the wrong ones included
        print("\n".join(shown))
        if done.returncode:
            failed.append(title)
    print(f"\n{'FAILED: ' + ', '.join(failed) if failed else 'All steps passed'} "
          f"in {time.monotonic() - started:.1f} s. Read out/t1/t1.md, out/t2/t2.md, "
          f"out/t2/t2_wonderbread.md and out/scorecard.md.")
    return 1 if failed else 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
