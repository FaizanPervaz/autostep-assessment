"""One command for everything: both tools on their samples, a second business, the tests and the scorecard.

``python run.py``: Python 3.11 or newer, nothing to install, no network. Results are written to out/.
"""

import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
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


CORES = os.cpu_count() or 1
TEST_PROCESSES = min(3, CORES)
STEPS_AT_ONCE = 1 if CORES == 1 else max(2, CORES // 2)  # one core: one step after another
# These take longest, so they are started first; the order changes only how long the run takes.
SLOW_TESTS = ("test_portability", "test_harness", "test_advice", "test_proofs", "test_scoring")


def _python(command: list) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", *command], cwd=ROOT, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=os.environ | {"PYTHONIOENCODING": "utf-8"})


def _tests() -> tuple[int, list]:
    """Every test file in its own process, several at a time, summed up the way one run of them reads."""
    names = sorted((p.stem for p in (ROOT / "tests").glob("test_*.py")), key=lambda n: (n not in SLOW_TESTS, n))
    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=TEST_PROCESSES) as pool:
        done = list(pool.map(lambda name: (name, _python(["unittest", "-q", f"tests.{name}"])), names))
    ran = skipped = 0
    bad, said = 0, []
    for name, result in done:
        count = re.search(r"(?m)^Ran (\d+) tests?", result.stderr)
        ran += int(count[1]) if count else 0
        skipped += sum(int(n) for n in re.findall(r"skipped=(\d+)", result.stderr))
        if result.returncode or not count:  # a file that fails or does not load is shown whole
            bad += 1
            said += [f"tests/{name}.py:", *(result.stdout + result.stderr).strip().splitlines()]
    verdict = f"FAILED ({bad} test file{'s' if bad != 1 else ''})" if bad else \
        "OK" + (f" (skipped={skipped})" if skipped else "")
    summary = ["-" * 70, f"Ran {ran} tests in {time.monotonic() - started:.3f}s", "", verdict]
    return 1 if bad else 0, said + summary


def _step(command: list) -> tuple[int, list]:
    """``(exit code, the lines to show)`` of one step."""
    if command[0] == "unittest":
        code, said = _tests()
        return code, said if code else said[-4:]
    done = _python(command)
    said = (done.stdout + done.stderr).strip().splitlines()
    # The first tool prints its page: the decision stands at the top. The others end with their result.
    shown = [line for line in said if line.strip()][:5] if command[0] == "blockers" else said[-4:]
    if command[0] == "harness.scenarios":
        shown = said  # the counts are the result, the wrong ones included
    return done.returncode, shown


def main():
    failed = []
    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=STEPS_AT_ONCE) as pool:  # printed in the order of the list
        running = [pool.submit(_step, command) for _, command in STEPS]
        for (title, command), step in zip(STEPS, running):
            print(f"\n== {title}: python -m {' '.join(command)}", flush=True)
            code, shown = step.result()
            print("\n".join(shown), flush=True)
            if code:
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
