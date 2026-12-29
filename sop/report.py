"""The result in plain English."""


def _evidence(items: list[dict]) -> str:
    shown = "; ".join(f"{e['instance']} {e['event_id']} {_s(e['start_s'])}-{_s(e['end_s'])}s" for e in items[:6])
    return shown + (f"; and {len(items) - 6} more (in the JSON)" if len(items) > 6 else "")


def _s(value) -> str:
    return f"{value:.1f}".removesuffix(".0")


def _workflow(flow: dict) -> list[str]:
    lines = [f"## Procedure {flow['id']}", "",
             f"- Purpose: {flow['purpose']}", f"- Starts when: {flow['trigger']}",
             f"- Tools: {', '.join(flow['tools'])}", f"- Done for: {flow['record']}",
             f"- Finished when: {flow['done_when']}", "", "### Steps", ""]
    for step in flow["common"]:
        lines.append(f"{step['number']}. **{step['title']}.**")
        lines.append(f"   - Needs: {'; '.join(step['inputs']) or 'not recorded'}")
        lines.append(f"   - Gives: {'; '.join(step['outputs'])}")
        if step["check"]:
            lines.append(f"   - Check: {step['check']}.")
        lines += [f"   - Decision: {s}" for s in step["decisions"]]
        lines += [f"   - Exception: {s}" for s in step["exceptions"]]
        lines.append(f"   - Seen: {_evidence(step['evidence'])}")
    if flow["variants"]:
        lines += ["", "### Variants", ""]
        lines += [f"- {v['title']}: {', '.join(v['instances'])} ({', '.join(v['events'])})." for v in flow["variants"]]
    if flow["other_order"]:
        lines += ["", f"Common steps in another order: {', '.join(flow['other_order'])}."]
    lines += ["", "### The runs", ""]
    lines += [f"- {m['instance']}: {m['status']}, confidence {m['confidence']} ({m['why']})"
              + (f"; did not do: {', '.join(m['missing'])}" if m["missing"] else "") + "." for m in flow["matches"]]
    scores = [s["score"] for s in flow["similarity"]]
    lines += ["", "### Why these runs", "",
              f"- {', '.join(flow['instances'])} count as the same workflow: they share application and action steps, "
              f"similarity {min(scores)} to {max(scores)} (grouped from {flow['similar_at_least']})."]
    lines += [f"- {o['instance']}: {o['relation']} ({o['status']}, confidence {o['confidence']}), similarity "
              f"{o['score']}: {o['why']}."
              for o in flow["left_out"]]
    return lines + [""]


def text(result: dict) -> str:
    lines = ["# Procedure from recorded work", ""]
    for flow in result["workflows"]:
        lines += _workflow(flow)
    lines += [f"## Time ({result['active_basis']})", ""]
    for item in result["instances"]:
        stops = "".join(f"; interrupted by {', '.join(s['by'])}" for s in item["interruptions"])
        lines.append(f"- {item['id']}: {item['status']}, active {item['active_s']}s of {item['elapsed_s']}s elapsed{stops}")
    lines += ["", f"Doubled events left out: {len(result['removed_duplicates'])}. "
              f"Pauses left out: {len(result['idle_gaps'])}."]
    if score := result.get("evaluation"):
        lines += ["", "## Checked against the dataset's labels afterwards", "",
                  f"- {score['runs']} runs, put into {score['groups']} groups."]
        for name, key in (("task number", "by_task_number"), ("task template", "by_task_template")):
            if found := score.get(key):
                lines.append(f"- By {name}: {found['both']} of {found['pairs_grouped_together']} pairs grouped together "
                             f"share it (precision {found['precision']}); {found['both']} of "
                             f"{found['pairs_with_one_label']} pairs that share it were grouped (recall {found['recall']}).")
    for demo in result["video"].get("demos", []):
        score = demo["agreement"]
        lines += ["", f"## From the recording: {demo['instance']} ({demo['frames']} frames)", "", demo["task"], ""]
        lines += [f"{n}. {s.get('application', '')}, {s.get('screen', '')}: {s.get('action', '')} (frame {s.get('frame', '?')})"
                  for n, s in enumerate(demo["steps"], 1)]
        lines += ["", f"Against the action trace: {score['also_named_from_frames']} of {score['click_targets_in_trace']} "
                      "clicked labels are also named from the frames."]
    if result["video"]["note"]:
        lines += ["", result["video"]["note"].capitalize() + "."]
    lines += [f"Warning: {w}." for w in result["warnings"]]
    return "\n".join(lines) + "\n"
