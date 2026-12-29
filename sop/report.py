"""The result in plain English."""


def text(result: dict) -> str:
    lines = ["# Procedure from recorded work", ""]
    for flow in result["workflows"]:
        lines += [f"## Workflow {flow['id']}", "",
                  f"Seen in {', '.join(flow['instances'])}. Complete: {', '.join(flow['complete']) or 'none'}."
                  + (f" Not finished: {', '.join(flow['incomplete'])}." if flow["incomplete"] else ""), ""]
        for step in flow["common"]:
            where = ", ".join(f"{e['instance']} {e['event_id']} at {e['start_s']}s" for e in step["evidence"])
            lines.append(f"{step['number']}. In {step['app']}, {step['action']}.")
            lines.append(f"   - Inputs: {'; '.join(step['inputs']) or 'not recorded'}")
            lines.append(f"   - Outputs: {'; '.join(step['outputs'])}")
            lines.append(f"   - Decisions: {'; '.join(step['decisions']) or 'none observed'}")
            lines.append(f"   - Exceptions: {'; '.join(step['exceptions']) or 'none observed'}")
            lines.append(f"   - Evidence: {where}")
        if flow["variants"]:
            lines += ["", "Variants (not in most runs):"]
            lines += [f"- {v['step']} in {', '.join(v['instances'])} ({', '.join(v['events'])})" for v in flow["variants"]]
        if flow["other_order"]:
            lines += ["", f"Common steps in another order: {', '.join(flow['other_order'])}."]
        lines.append("")
    lines += [f"## Time ({result['active_basis']})", ""]
    for item in result["instances"]:
        stops = "".join(f"; interrupted by {', '.join(s['by'])}" for s in item["interruptions"])
        lines.append(f"- {item['id']}: {item['status']}, active {item['active_s']}s of {item['elapsed_s']}s elapsed{stops}")
    lines += ["", f"Doubled events left out: {len(result['removed_duplicates'])}. "
              f"Pauses left out: {len(result['idle_gaps'])}."]
    if result["video"]["note"]:
        lines += ["", result["video"]["note"].capitalize() + "."]
    lines += [f"Warning: {w}." for w in result["warnings"]]
    return "\n".join(lines) + "\n"
