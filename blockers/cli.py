"""python -m blockers INPUT --out OUT [--set key.path=value] [--vocabulary FILE] [--scenarios FILE]"""

import argparse
import json
import sys
import time
from pathlib import Path

from blockers import report, scenarios
from blockers import readers

DEFAULT_SCENARIOS = Path(__file__).resolve().parents[1] / "config" / "scenarios.json"


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def _run(args, started: float) -> int:
    from blockers import causes, ingest
    from common import runinfo

    data = ingest.load(args.input, args.set)
    if args.set:
        data["changed_for_this_run"] = [change.split("=", 1)[0] for change in args.set]
    # The rules read unless a reader is asked for; then its report says who read what, or why it did not run.
    reader = None if args.reader == "rules" else readers.read(data, args.reader, args.vocabulary)
    traced = causes.analyse(data, args.vocabulary, reader)
    result = report.analyse(data, traced)
    result["run"] = runinfo.run_block(started)
    out = Path(args.out)
    target = out if out.suffix == ".json" else out / "t1.json"
    _write(target, json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    changed = scenarios.run(data, traced, json.loads(Path(args.scenarios).read_text(encoding="utf-8")))
    behind = target.with_name(f"{target.stem}_details.md")
    text = report.page(result, changed, behind.name)
    _write(target.with_suffix(".md"), text)
    _write(behind, report.details(result, changed))
    _write(target.parent / "scenarios.json", json.dumps(changed, indent=2, ensure_ascii=False) + "\n")
    print(text)
    print(f"written: {target}")
    return 0


def main(argv: list | None = None) -> int:
    started = time.monotonic()
    parser = argparse.ArgumentParser(prog="python -m blockers", description="What is blocked, what it is worth, "
                                                                            "and the smallest next step.")
    parser.add_argument("input", help="JSON file: the business context with its records")
    parser.add_argument("--out", default="out", help="folder, or a path ending in .json")
    parser.add_argument("--set", action="append", default=[], metavar="KEY=VALUE", help="change one input value")
    parser.add_argument("--vocabulary", help="JSON file with the state words of this business")
    parser.add_argument("--reader", choices=readers.NAMES, default="rules",
                        help="who reads the policy and notes: claude sends them to Anthropic; the default sends nothing")
    parser.add_argument("--scenarios", default=DEFAULT_SCENARIOS, help="JSON file of changes to compare")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        return _run(args, started)
    except Exception as failure:  # one readable sentence, never a traceback
        said = str(failure).strip().splitlines()
        print(f"error: {said[0] if said else type(failure).__name__}", file=sys.stderr)
        return 2
