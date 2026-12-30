"""``python -m harness [--cases FOLDER ...] [--out FOLDER]``: exit 1 when any case fails or none is found."""

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from harness import report, generate
from harness.run import ROOT, run_case


SEEDS = 25


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m harness", description="Run the case files.")
    parser.add_argument("--cases", action="append", type=Path, help="a folder with t1/ and t2/; may be repeated")
    parser.add_argument("--out", type=Path, default=Path("out"))
    for stream in (sys.stdout, sys.stderr):  # a console that cannot show a character must not end the run
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    args = parser.parse_args(argv)
    # Every folder but the inputs: a case in a mistyped folder must fail, not vanish.
    files = sorted((p for folder in args.cases or [ROOT / "cases"] for p in folder.glob("*/*.json")
                    if p.parent.name != "inputs"),
                   key=lambda p: (p.parent.name, p.name))
    if not files:
        print("no case files found", file=sys.stderr)
        return 1
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(run_case, files))
    lines = json.loads((Path(__file__).parent / "lines.json").read_text(encoding="utf-8"))
    summary = report.summarise(results, lines)
    args.out.mkdir(parents=True, exist_ok=True)
    # A fixed set of made-up businesses; more with: python -m harness.generate --seeds 300
    made = generate.run(range(SEEDS)) if not args.cases else []
    seeded = f"\n## Made-up businesses\n\n{generate.line(made)}\n" if made else ""
    summary["made_up"] = made
    (args.out / "scorecard.md").write_text(report.markdown(summary, results) + seeded, encoding="utf-8",
                                           newline="\n")
    (args.out / "scorecard.json").write_text(json.dumps(summary | {"cases": results}, indent=2, ensure_ascii=False)
                                             + "\n", encoding="utf-8", newline="\n")
    for r in results:
        if r.get("cautious"):
            print(f"  CAUTIOUS {r['name']}: {r['why']}")
        elif r.get("differs"):
            print(f"  DIFFERS {r['name']}: {r['why']}")
        elif not r["pass"]:
            first = next(c for c in r["checks"] if not c["pass"])
            print(f"  FAIL {r['name']}: {first['check']}: expected {first['expected']!r}, got {first['got']!r}"[:200])
    if made:
        print(generate.line(made))
    # The total goes last: run.py shows only the last lines.
    print(f"cases: {summary['cases_pass']} pass, {summary['cases_cautious']} cautious, {summary['cases_differ']} differ, "
          f"{summary['cases_fail']} fail; "
          f"claims not shown: {len(summary['not_shown'])}. See {args.out / 'scorecard.md'}")
    return 1 if summary["cases_fail"] or any(m["outcome"] == "fail" for m in made) else 0


if __name__ == "__main__":
    sys.exit(main())
