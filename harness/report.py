"""The scorecard: no times and a fixed order, so two runs of the same code give the same bytes."""

import json


def _short(value):
    text = json.dumps(value, ensure_ascii=False, sort_keys=True)
    return text if len(text) <= 80 else text[:77] + "..."


def summarise(results, lines):
    """Per claimed line: the cases that show it. A line with no case is "not shown", never a pass."""
    names = {key: lines.get(key, key) for key in set(lines) | {p for r in results for p in r["proves"]}}
    table = []
    for key, name in sorted(names.items(), key=lambda kv: (not kv[0].isdigit(), int(kv[0]) if kv[0].isdigit() else 0, kv[0])):
        cases = [r for r in results if key in r["proves"]]
        state = "not shown" if not cases else "pass" if all(r["pass"] for r in cases) \
            else "cautious" if all(r["pass"] or r.get("cautious") for r in cases) \
            else "differs" if all(r["pass"] or r.get("cautious") or r.get("differs") for r in cases) else "FAIL"
        table.append({"line": name, "result": state, "cases": [r["name"] for r in cases]})
    careful = sum(bool(r.get("cautious")) for r in results)
    differing = sum(bool(r.get("differs")) for r in results)
    return {"cases_pass": sum(r["pass"] for r in results), "cases_cautious": careful, "cases_differ": differing,
            "cases_fail": sum(not r["pass"] for r in results) - careful - differing,
            "not_shown": [row["line"] for row in table if row["result"] == "not shown"], "lines": table}


def markdown(summary, results):
    missing = summary["not_shown"]
    differing = [r for r in results if r.get("differs")]
    out = ["# Scorecard", "",
           f"**{summary['cases_pass']} cases pass, {summary['cases_cautious']} cautious, {summary['cases_fail']} fail, "
           f"{len(missing)} claims not shown**"
           + (f" ({'; '.join(missing)})" if missing else ""), "",
           "| What is claimed | Result | Cases |", "|---|---|---|"]
    if differing:
        out[3:3] = [f"Differs from the advice written by hand, neither pass nor fail: "
                    + "; ".join(f"{r['name']} ({r['why']})" for r in differing) + ".", ""]
    out += [f"| {row['line']} | {row['result']} | {', '.join(row['cases']) or '-'} |" for row in summary["lines"]]
    out += ["", "## Cases", ""]
    for r in results:
        state = "pass" if r["pass"] else "CAUTIOUS" if r.get("cautious") else "DIFFERS" if r.get("differs") else "FAIL"
        out += [f"### {state}: {r['name']}", ""]
        if r.get("cautious"):
            out += [f"Cautious, not right and not wrong: {r['why']}", ""]
        if r["worked_out"]:
            out += [f"Worked out by hand: {r['worked_out']}", ""]
        out += [f"- {'ok' if c['pass'] else 'FAIL'} {c['check']}: expected {_short(c['expected'])}, got {_short(c['got'])}"
                for c in r["checks"]] + [""]
    return "\n".join(out)
