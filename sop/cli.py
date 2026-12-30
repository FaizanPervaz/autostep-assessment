"""``python -m sop TRACE.json [--out FOLDER] [--config FILE]``"""

import argparse
import json
import re
import sys
import time
from pathlib import Path

from sop import evaluate, ingest_trace, ingest_wonderbread, pipeline, report, vision
from sop.events import InputError

CONFIG = Path(__file__).resolve().parents[1] / "config" / "sop.json"
CACHE = CONFIG.parents[1] / "fixtures" / "t2" / "vision"


def load_config(path: Path | str | None = None) -> dict:
    """The shipped values, with whatever a given file sets instead."""
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    if path:
        try:
            config |= json.loads(Path(path).read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as error:
            raise InputError(f"cannot use the config file: {type(error).__name__}") from None
        for key, shipped in json.loads(CONFIG.read_text(encoding="utf-8")).items():
            kind = (int, float) if isinstance(shipped, (int, float)) else type(shipped)
            if not isinstance(config.get(key), kind) or isinstance(config.get(key), bool):
                raise InputError(f'the config value "{key}" must be a {type(shipped).__name__}')
        try:
            re.compile(config["record_pattern"])
        except re.error:
            raise InputError('the config value "record_pattern" is not a valid pattern') from None
    return config


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m sop",
                                     description="An action trace (.json), or demonstrations (folder or .zip), "
                                                 "to a procedure with evidence.")
    parser.add_argument("trace", type=Path)
    parser.add_argument("--out", type=Path, default=Path("out"))
    parser.add_argument("--config", type=Path)
    parser.add_argument("--name", default="t2", help="name of the two files written")
    parser.add_argument("--workflow", help="id of the workflow to write first (else the one seen most)")
    parser.add_argument("--vision", choices=("cached", "live", "off"), default="cached",
                        help="read demonstrations' screenshots with a vision model (live needs a signed-in claude)")
    for stream in (sys.stdout, sys.stderr):  # a console that cannot show a character must not end the run
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    args = parser.parse_args(argv)
    started = time.perf_counter()
    try:
        adapter = ingest_wonderbread if args.trace.is_dir() or args.trace.suffix.lower() == ".zip" else ingest_trace
        config = load_config(args.config)
        notes: list = []
        events = (adapter.load(args.trace, config.get("person_fields", [])) if adapter is ingest_trace
                  else adapter.load(args.trace, notes))
        result = pipeline.analyse(events, config, intervals=adapter is ingest_trace)
        result["warnings"] += notes
        if adapter is ingest_wonderbread:
            for instance in result["instances"]:
                instance["recording"] = adapter.recording(args.trace, instance["steps"][0]["source"])
        if adapter is ingest_wonderbread and args.vision != "off":
            vision.add(result, lambda source, limit: adapter.frames(args.trace, source, limit), CACHE,
                       args.vision == "live", config)
            vision.stored(result, CACHE.parent / "video")
    except InputError as error:
        print(f"input not usable: {error}", file=sys.stderr)
        return 2
    except Exception as error:  # a value no check foresaw: one sentence, never a traceback
        print(f"input not usable: the data or config holds something unexpected ({type(error).__name__})",
              file=sys.stderr)
        return 2
    if args.workflow:
        named = [flow for flow in result["workflows"] if flow["id"] == args.workflow]
        if not named:
            print(f"input not usable: there is no workflow {args.workflow}; the workflows are "
                  f"{', '.join(flow['id'] for flow in result['workflows']) or 'none'}", file=sys.stderr)
            return 2
        result["workflows"] = named + [flow for flow in result["workflows"] if flow is not named[0]]
    labels = evaluate.templates(args.trace, [i["steps"][0]["source"] for i in result["instances"]]) \
        if adapter is ingest_wonderbread else {}
    result["evaluation"] = evaluate.evaluate(result, labels)  # last: the labels never reach what is above
    if adapter is ingest_wonderbread and result["evaluation"] is not None:
        result["evaluation"]["procedures"] = evaluate.compare_procedures(args.trace, result)
    calls = [d for d in result["video"].get("demos", []) if not d["cached"]]
    result["run"] = {"duration_s": round(time.perf_counter() - started, 3), "model_calls": len(calls),
                     "tokens": sum(d["tokens"] for d in calls), "connector_calls": 0,
                     "cost_usd": round(sum(d["cost_usd"] for d in calls), 4), "source": args.trace.name}
    try:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / f"{args.name}.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n",
                                                    encoding="utf-8", newline="\n")
        (args.out / f"{args.name}.md").write_text(report.text(result), encoding="utf-8", newline="\n")
        (args.out / f"{args.name}_detail.md").write_text(report.appendix(result), encoding="utf-8", newline="\n")
    except (OSError, UnicodeError) as error:
        print(f"cannot write to {args.out}: {type(error).__name__}", file=sys.stderr)
        return 2
    done = sum(i["status"] == "complete" for i in result["instances"])
    print(f"{len(result['instances'])} runs, {len(result['workflows'])} workflows, {done} complete; "
          f"written to {args.out / args.name}.json and .md")
    return 0
