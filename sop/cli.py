"""``python -m sop TRACE.json [--out FOLDER] [--config FILE]``"""

import argparse
import json
import sys
import time
from pathlib import Path

from sop import evaluate, ingest_trace, ingest_wonderbread, pipeline, report
from sop.events import InputError

CONFIG = Path(__file__).resolve().parents[1] / "config" / "sop.json"


def load_config(path: Path | str | None = None) -> dict:
    """The shipped values, with whatever a given file sets instead."""
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    if path:
        try:
            config |= json.loads(Path(path).read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as error:
            raise InputError(f"cannot use the config file: {type(error).__name__}") from None
    return config


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m sop",
                                     description="An action trace (.json), or demonstrations (folder or .zip), "
                                                 "to a procedure with evidence.")
    parser.add_argument("trace", type=Path)
    parser.add_argument("--out", type=Path, default=Path("out"))
    parser.add_argument("--config", type=Path)
    parser.add_argument("--name", default="t2", help="name of the two files written")
    args = parser.parse_args(argv)
    started = time.perf_counter()
    try:
        adapter = ingest_wonderbread if args.trace.is_dir() or args.trace.suffix.lower() == ".zip" else ingest_trace
        result = pipeline.analyse(adapter.load(args.trace), load_config(args.config))
    except InputError as error:
        print(f"input not usable: {error}", file=sys.stderr)
        return 2
    except Exception as error:  # a value no check foresaw: one sentence, never a traceback
        print(f"input not usable: the data or config holds something unexpected ({type(error).__name__})",
              file=sys.stderr)
        return 2
    result["evaluation"] = evaluate.evaluate(result)  # last: the labels never reach what is above
    result["run"] = {"duration_s": round(time.perf_counter() - started, 3), "model_calls": 0, "tokens": 0,
                     "connector_calls": 0, "cost_usd": 0.0, "source": args.trace.name}
    try:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / f"{args.name}.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n",
                                                    encoding="utf-8", newline="\n")
        (args.out / f"{args.name}.md").write_text(report.text(result), encoding="utf-8", newline="\n")
    except (OSError, UnicodeError) as error:
        print(f"cannot write to {args.out}: {type(error).__name__}", file=sys.stderr)
        return 2
    done = sum(i["status"] == "complete" for i in result["instances"])
    print(f"{len(result['instances'])} runs, {len(result['workflows'])} workflows, {done} complete; "
          f"written to {args.out / args.name}.json and .md")
    return 0
