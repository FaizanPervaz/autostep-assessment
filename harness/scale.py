"""How long both tools take and how much memory they need as the input grows: ``python -m harness.scale``.

The first tool gets a made-up business from ``harness.generate`` with its planted truth, grown to the size asked for:
one record in ten waited as the planted late record did, the others ran well, so the truth is the same at every size.
The second tool gets runs of one four-step task. Time is measured without ``tracemalloc``, peak memory in a second
run with it. Not part of ``run.py``.
"""

import argparse
import copy
import contextlib
import io
import json
import platform
import random
import sys
import tempfile
import time
import tracemalloc
from pathlib import Path

from blockers import cli as blockers_cli
from harness import generate
from sop import cli as sop_cli

SIZES_T1, SIZES_T2 = (100, 1000, 10000), (24, 240, 1000)


def business(size: int) -> tuple[dict, dict, dict]:
    """``(input, vocabulary, truth)``: the first seed that plants a removable wait with a gain, grown to ``size``."""
    for seed in range(1000):
        given, words, truth = generate.build(seed)
        if "delete" in truth and truth["wording"] == generate.OWN and truth["gains"] and truth["money"]["units"]:
            break
    by_name = {r["record"]: r for r in given["record_samples"]}
    late, smooth = by_name[truth["delete"]], by_name[truth["smooth"][0]]
    records = given["record_samples"]
    for number in range(len(records), size):
        kind = late if number % 10 == 0 else smooth
        record = copy.deepcopy(kind)
        record["record"] = f"X-{number}"
        for position, event in enumerate(record["source_events"]):
            event["id"] = f"x{number}-{position}"
        records.append(record)
        if kind is smooth:
            truth["smooth"].append(record["record"])
    random.Random(size).shuffle(records)
    return given, words, truth


def runs(size: int) -> dict:
    """An action trace with ``size`` runs of one task."""
    steps = (("Orders", "open"), ("Orders", "check"), ("Ledger", "enter"), ("Ledger", "save"))
    events = [{"event_id": f"e{run}-{number}", "start_s": run * 100 + number * 10, "end_s": run * 100 + number * 10 + 8,
               "app": app, "action": action, "screen_text": f"Invoice {action} IV-{run + 100}",
               "record_hint": f"IV-{run + 100}", "url": f"https://example.invalid/{app.lower()}"}
              for run in range(size) for number, (app, action) in enumerate(steps)]
    return {"events": events}


def measured(main, argv: list) -> tuple[float, float]:
    """``(seconds, peak MB)`` of one tool run; the tool's own printing is kept off the table."""
    with contextlib.redirect_stdout(io.StringIO()):
        started = time.perf_counter()
        code = main(argv)
        seconds = time.perf_counter() - started
        tracemalloc.start()
        main(argv)
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
    if code:
        raise SystemExit(f"the tool ended with {code}")
    return seconds, peak / 1e6


def t1(size: int, folder: Path) -> str:
    given, words, truth = business(size)
    (folder / "input.json").write_text(json.dumps(given), encoding="utf-8", newline="\n")
    (folder / "words.json").write_text(json.dumps(words), encoding="utf-8", newline="\n")
    seconds, peak = measured(blockers_cli.main, [str(folder / "input.json"), "--vocabulary", str(folder / "words.json"),
                                                 "--out", str(folder / "out")])
    result = json.loads((folder / "out" / "t1.json").read_text(encoding="utf-8"))
    outcome, said = generate.judge(truth, result)
    page = len((folder / "out" / "t1.md").read_text(encoding="utf-8").split())
    size_mb = (folder / "out" / "t1.json").stat().st_size / 1e6
    return (f"| {size:,} records | {seconds:.1f} | {peak:.0f} | {outcome}{': ' + said[0][:80] if said else ''} "
            f"| page {page} words, JSON {size_mb:.1f} MB |")


def t2(size: int, folder: Path) -> str:
    (folder / "trace.json").write_text(json.dumps(runs(size)), encoding="utf-8", newline="\n")
    seconds, peak = measured(sop_cli.main, [str(folder / "trace.json"), "--out", str(folder / "out")])
    result = json.loads((folder / "out" / "t2.json").read_text(encoding="utf-8"))
    flows = result["workflows"]
    right = len(flows) == 1 and len(flows[0]["instances"]) == size and len(flows[0]["common"]) == 4
    size_mb = (folder / "out" / "t2.json").stat().st_size / 1e6
    return f"| {size:,} runs | {seconds:.1f} | {peak:.0f} | {'pass' if right else 'FAIL'} | JSON {size_mb:.1f} MB |"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m harness.scale", description=__doc__.split(":")[0])
    parser.add_argument("--records", type=int, nargs="*", default=list(SIZES_T1))
    parser.add_argument("--runs", type=int, nargs="*", default=list(SIZES_T2))
    args = parser.parse_args(argv)
    print(f"{platform.system()} {platform.release()}, {platform.processor() or platform.machine()}, "
          f"Python {platform.python_version()}")
    print("| Input | Seconds | Peak MB | Against the truth | Output |\n|---|---|---|---|---|", flush=True)
    for one, sizes in ((t1, args.records), (t2, args.runs)):
        for size in sizes:
            with tempfile.TemporaryDirectory() as folder:
                print(one(size, Path(folder)), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
