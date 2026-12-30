"""One case: build its input, call the tool as a user would, check the result."""

import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from harness import advice, compare, load

ROOT = Path(__file__).resolve().parent.parent


def check(path, expected, got, passed):
    return {"check": path, "expected": expected, "got": got, "pass": bool(passed)}


def run_case(path, root=ROOT):
    started = time.monotonic()
    path = Path(path)
    result = {"file": path.name, "name": path.stem, "proves": [], "worked_out": None, "checks": []}
    careful, output, case = None, {}, {}
    hedged = False  # the hand judgement allows this more careful advice: not a pass
    ruling, ruled = None, False  # a difference from the hand value that was looked at: shown, neither pass nor fail
    try:
        case = load.read(path)
        careful = case.get("cautious")
        result.update(name=case["name"], proves=[str(p) for p in case.get("proves", [])],
                      worked_out=case.get("worked_out"))
        tool = load.TOOLS.get(path.parent.name)
        if not tool:
            raise load.CaseError("the case must stand in a folder named t1 or t2")
        text = load.input_text(case, root)
        with tempfile.TemporaryDirectory() as folder:
            given, out = Path(folder) / "input.json", Path(folder) / "out"
            given.write_text(text, encoding="utf-8")
            done = subprocess.run([sys.executable, "-m", tool, str(given), "--out", str(out), *case.get("args", [])],
                                  cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace",
                                  timeout=600)
            checks = result["checks"]
            checks.append(check("exit code", case["exit"], done.returncode, done.returncode == case["exit"]))
            quiet = "Traceback" not in done.stderr + done.stdout
            checks.append(check("no traceback", True, quiet, quiet))
            written = "".join(p.read_text(encoding="utf-8") for p in sorted(out.rglob("*")) if p.is_file())
            said = done.stdout.replace(str(folder), "") + done.stderr.replace(str(folder), "") + written
            for item in case.get("absent", []):
                checks.append(check(f"absent {item}", "not there", "there" if item[5:] in said else "not there",
                                    item[5:] not in said))
            name = out / ("t1.json" if tool == "blockers" else "t2.json")
            output = json.loads(name.read_text(encoding="utf-8")) if name.exists() else {}
            if case["exit"] == 0:  # without a result every "not there" would hold
                checks.append(check("a result was written", True, bool(output), bool(output)))
            for where, want in case.get("expect", {}).items():
                got = compare.lookup(output, where)
                checks.append(check(where, want, got, compare.matches(want, got)))
            if tool == "blockers" and path.resolve().parent == Path(root, "cases", "t1").resolve():
                entries = advice.load(Path(root, "fixtures", "advice")).get(path.stem)
                if not entries:
                    checks.append(check("expected advice", "written by hand for this case", "none written", False))
                else:
                    ruling = advice.rulings(Path(root, "fixtures", "advice")).get(path.stem)
                    verdict, want, got = advice.judge(entries, done.returncode, output, ruling)
                    hedged, ruled = verdict == "careful", verdict == "ruled differs"
                    checks.append(check("expected advice", want, got, verdict == "right"))
            if tool == "blockers" and done.returncode == 0:
                page = out / "t1.md"
                broken = compare.rules(output, json.loads(text))
                changed = out / "scenarios.json"  # the page's table of changed figures comes from this file
                whole = output | {"scenarios": json.loads(changed.read_text(encoding="utf-8")) if changed.exists() else []}
                shown = page.read_text(encoding="utf-8") if page.exists() else ""
                for item in case.get("present", []):
                    checks.append(check(f"present {item}", "there", "there" if item[5:] in shown else "not there",
                                        item[5:] in shown))
                broken += compare.page_rules(whole, shown)
                others = {"overnight"}  # said once by the page about a business where nothing waited overnight
                for other in (*(Path(root) / "fixtures" / "t1").glob("*.json"), *(Path(root) / "cases" / "inputs").glob("*.json")):
                    try:
                        others |= compare.business_words(json.loads(other.read_text(encoding="utf-8")))
                    except (ValueError, AttributeError):
                        pass  # the deliberately broken input
                broken += compare.leaks(shown, text + json.dumps(load.read(path).get("args", [])), others)
                checks += [check(f"rule: {rule}", "holds", how, False) for rule, how in broken]
                if not broken:
                    checks.append(check("rules of every result", "hold", "hold", True))
    except (load.CaseError, subprocess.TimeoutExpired, OSError, ValueError) as error:
        result["checks"].append(check("the case itself", "runs", f"{type(error).__name__}: {error}", False))
    result["pass"] = all(c["pass"] for c in result["checks"])
    result["cautious"], result["differs"], result["why"] = False, False, None
    failed = [c for c in result["checks"] if not c["pass"] and not ((hedged or ruled) and c["check"] == "expected advice")]
    if hedged and not failed:
        result["cautious"] = True
        result["why"] = ruling["why"] if ruling else "asks where the hand judgement would remove, or asks about it"
    elif ruled and not failed:
        result["differs"], result["why"] = True, ruling["why"]
    elif failed and careful and output:
        named = all(c["check"] in case["expect"] for c in failed)
        if named and all(compare.matches(want, compare.lookup(output, where)) for where, want in careful["expect"].items()):
            result["cautious"], result["why"] = True, careful["why"]
    result["duration_s"] = round(time.monotonic() - started, 2)
    return result
