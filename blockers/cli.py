"""python -m blockers INPUT --out OUT [--set key.path=value] [--vocabulary FILE] [--scenarios FILE]"""

import argparse
import json
import sys
import time
from pathlib import Path

from blockers import report, scenarios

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
    for given in args.answer:  # "wait_required.<step>=yes|no": the person's answer to the page's question
        name, _, value = given.partition("=")
        kind, _, step = name.partition(".")
        if kind != "wait_required" or not step or value not in ("yes", "no"):
            raise ingest.InputError(f"--answer takes wait_required.STEP=yes or =no, not {given!r}")
        data.setdefault("answers", {}).setdefault("wait_required", {})[step] = value
    traced = causes.analyse(data, args.vocabulary)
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
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["verify"]:  # two periods compared; a file of that name is given as ./verify
        from blockers import verify

        return verify.main(argv[1:])
    parser = argparse.ArgumentParser(prog="python -m blockers", description="What is blocked, what it is worth, "
                                                                            "and the smallest next step.")
    parser.add_argument("input", help="JSON file: the business context with its records")
    parser.add_argument("--out", default="out", help="folder, or a path ending in .json")
    parser.add_argument("--set", action="append", default=[], metavar="KEY=VALUE", help="change one input value")
    parser.add_argument("--vocabulary", help="JSON file with the state words of this business")
    parser.add_argument("--answer", action="append", default=[], metavar="wait_required.STEP=yes|no",
                        help="your answer whether the wait before a step is required")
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
