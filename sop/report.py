"""The result in plain English."""

from common.text import one_line
import re


def _order(name: str) -> list:
    """Run names in the order a person counts them: CL-9 before CL-10."""
    return [int(part) if part.isdigit() else part for part in re.split(r"(\d+)", name)]


def _where(other: dict) -> str:
    if with_ := other["grouped_with"]:
        return f"grouped with {', '.join(sorted(with_, key=_order))} in a procedure of their own"
    return "lookalike" if other["status"] == "lookalike" else "the only run of its kind"


SHOWN = 20  # runs listed on a page; all of them are in the JSON


def _some(lines: list[str], total: int) -> list[str]:
    return lines[:SHOWN] + ([f"- and {total - SHOWN} more (in the JSON)."] if total > SHOWN else [])


def _safe(value):
    """The result as it may be printed: no text of the input can start a line or open a column. Names that differ
    stay different."""
    if isinstance(value, str):
        return one_line(value).replace("|", "\\|")
    if isinstance(value, dict):
        return {_safe(key): _safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_safe(item) for item in value]
    return value


def _s(value) -> str:
    if value is None:
        return "not known"
    return f"{value:.1f}".removesuffix(".0")


def _span(run: dict, name: str, unit: str = "") -> str:
    """A run's time: "at least" and the unit only where there is a number to say them of."""
    if run.get(name) is None:
        return _s(None)
    return ("at least " if run.get("at_least") else "") + _s(run[name]) + unit


def _evidence(items: list[dict]) -> str:
    shown = "; ".join(f"{e['instance']} {e['event_id']} " + (f"{_s(e['start_s'])} s, end not given" if e["end_s"] is None
                      else f"{_s(e['start_s'])}-{_s(e['end_s'])}s") for e in items[:3])
    return shown + (f"; and {len(items) - 3} more (in the JSON)" if len(items) > 3 else "")


def _plain(title: str) -> str:
    return " ".join(title.replace("<record>", "").split())


def _title(flow: dict) -> str:
    """The job in plain words: where it starts and where it ends."""
    if not flow["common"]:
        return flow["id"]
    first, last = _plain(flow["common"][0]["title"]), _plain(flow["common"][-1]["title"])
    return first if first == last else f"{first}, through to {last}"


def _summary(flow: dict, instances: dict) -> list[str]:
    """One paragraph on top: the job, how long it takes, where it breaks."""
    took = flow.get("median_active_s_complete")
    guessed = any(instances[i]["active_basis"] == "estimated" for i in flow["instances"])
    time = "how long a finished run takes is not known" if took is None else \
        f"a finished run takes {'an estimated ' if guessed else ''}{_s(took)} s of active work"
    steps = [(step["app"].lower(), step["action"]) for step in flow["common"]]
    breaks = []
    for match in flow["matches"]:
        done = [i for i, step in enumerate(steps, 1)
                if f"{step[0]}: {step[1]}" not in [m.lower() for m in match["missing"]]]
        if match["status"] == "incomplete":
            breaks.append(f"{match['instance']} did not finish" + (f" (stopped after step {done[-1]})" if done else ""))
        elif match.get("failed"):
            breaks.append(f"{match['instance']} shows a failed or odd step")
    where = "; ".join(breaks[:3]) + (f"; and {len(breaks) - 3} more" if len(breaks) > 3 else "") or "no run broke off"
    return [f"**In short:** {_title(flow)}. Seen {len(flow['instances'])} times, finished {len(flow['complete'])}; "
            f"{time}. Where it breaks: {where}.", ""]


def _workflow(flow: dict) -> list[str]:
    """The consolidated procedure on its own: what a new colleague works by."""
    lines = [f"## Procedure: {_title(flow)}", "",
             f"- Purpose: {flow['purpose']}", f"- Starts when: {flow['trigger']}",
             f"- Tools: {', '.join(flow['tools'])}", f"- Seen in {len(flow['instances'])} runs, "
             f"{len(flow['complete'])} finished", f"- Finished when: {flow['done_when']}", "", "### Steps", ""]
    if any(not step["decisions"] or not step["exceptions"] for step in flow["common"]):
        lines += [f"Where a step lists no decision or exception, none was seen in {len(flow['instances'])} runs.", ""]
    for step in flow["common"]:
        lines.append(f"{step['number']}. **{step['title']}.**")
        lines.append(f"   - Needs: {'; '.join(step['inputs']) or 'not recorded in the trace'}")
        gives = "not recorded in the trace" if step["outputs"] == ["not recorded"] else "; ".join(step["outputs"])
        lines.append(f"   - Gives: {gives}")
        if step["check"]:
            lines.append(f"   - Check: {step['check']}.")
        lines += [f"   - Decision: {s}" for s in step["decisions"][:5]]
        lines += [f"   - Exception: {s}" for s in step["exceptions"][:5]]
        if len(step["exceptions"]) > 5:
            lines.append(f"   - and {len(step['exceptions']) - 5} more exceptions (in the JSON).")
        lines.append(f"   - Seen: {_evidence(step['evidence'])}")
    if flow["variants"]:
        lines += ["", "### Variants", ""] + [f"- {v['words']}" for v in flow["variants"]]
    if flow["other_order"]:
        lines += ["", f"Common steps in another order: {', '.join(flow['other_order'])}."]
    return lines + [""]


def _repeated(result: dict) -> list:
    """The other procedures of the recording that were finished more than once."""
    return [flow for flow in result["workflows"][1:] if len(flow["complete"]) > 1]


def _also(result: dict) -> list[str]:
    if not (others := _repeated(result)):
        return []
    lines = ["## Also repeated in this recording", ""]
    for flow in others:
        runs = ", ".join(sorted(flow["instances"], key=_order)[:8])
        lines.append(f"- {_title(flow)}: {len(flow['instances'])} runs, {len(flow['complete'])} finished ({runs}). "
                     f"{flow['purpose']} To write it here: run again with `--workflow {flow['id']}`.")
    return lines + [""]


def _runs(flow: dict, instances: dict, cap, elsewhere: frozenset = frozenset()) -> list[str]:
    lines = ["## The runs", "", "| Run | Status | Confidence | Active (s) | Elapsed (s) | Did not do |",
             "|---|---|---|---|---|---|"]
    head = len(lines)
    for match in sorted(flow["matches"], key=lambda m: _order(m["instance"])):
        run = instances[match["instance"]]
        mark = " estimated" if run["active_basis"] == "estimated" else ""
        said = {"failed": "a step failed", "differs": "a result differs", "again": "a step done again"}
        missing = ", ".join([*match["missing"], *(said[kind] for kind in match.get("odd") or [])])
        lines.append(f"| {match['instance']} | {match['status']} | {match['confidence']} | {_span(run, 'active_s')}{mark} "
                     f"| {_span(run, 'elapsed_s')} | {missing or '-'} |")
    if len(flow["matches"]) > SHOWN:
        lines[head + SHOWN:] = [f"| and {len(flow['matches']) - SHOWN} more (in the JSON) | | | | | |"]
    if any(instances[m["instance"]]["active_basis"] == "estimated" for m in flow["matches"]):
        lines += ["", f"Estimated: the source gives moments, so each action counts until the next, at most {cap} s."]
    scores = [s["score"] for s in flow["similarity"]]
    lines += ["", f"Counted as one workflow: the telling steps are shared and the runs end in the same place "
                  f"(similarity {min(scores)} to {max(scores)}, grouped from {flow['similar_at_least']}).", "",
              "## Left out, and why", ""]
    close = sorted((o for o in flow["left_out"] if o["relation"] != "unrelated" or o["status"] == "lookalike"),
                   key=lambda o: _order(o["instance"]))
    lines += _some([f"- {o['instance']}: {o['relation']} ({_where(o)}, confidence {o['confidence']}), similarity "
                    f"{o['score']}: {o['why']}." for o in close], len(close))
    rest = sum(o["instance"] not in elsewhere for o in flow["left_out"] if o not in close)
    if rest:
        lines.append(f"- {rest} more runs are unrelated (listed in the JSON).")
    return lines + [""]


def _sources(result: dict) -> list[str]:
    lines = ["## Where each run comes from", "",
             "For checking against the dataset. Nothing here was used to build or group anything.", "",
             "| Run | Trace file | Recording | Started |", "|---|---|---|---|"]
    for run in sorted(result["instances"], key=lambda r: _order(r["id"])):
        source = run["steps"][0]["source"]
        lines.append(f"| {run['id']} | {source} | {run.get('recording') or '-'} | {run.get('started') or '-'} |")
    if len(result["instances"]) > SHOWN * 2:
        del lines[-(len(result["instances"]) - SHOWN * 2):]
        lines.append(f"| and {len(result['instances']) - SHOWN * 2} more (in the JSON) | | | |")
    return lines + [""]


def _time(result: dict) -> list[str]:
    cap = result.get("gap_cap_s")
    lines = [f"## Active time per run ({result['active_basis']})", ""]
    if result["active_basis"] == "estimated":
        lines += [f"The source gives moments, not intervals: each action counts until the next, at most {cap} s.", ""]
    for run in sorted(result["instances"], key=lambda r: _order(r["id"])):
        stops = "".join(f"; interrupted by {', '.join(s['by'])}" for s in run["interruptions"])
        lines.append(f"- {run['id']}: {run['status']}, active {_span(run, 'active_s', ' s')} of "
                     f"{_span(run, 'elapsed_s', ' s')}{stops}")
    total = len(result["instances"])
    if total > SHOWN * 2:
        del lines[-(total - SHOWN * 2):]
        lines.append(f"- and {total - SHOWN * 2} more (in the JSON).")
    return lines + ["", f"Doubled events left out: {len(result['removed_duplicates'])}. "
                        f"Pauses left out: {len(result['idle_gaps'])}.", ""]


def _screens(result: dict) -> list[str]:
    lines = []
    for demo in result["video"].get("demos", []):
        score = demo["agreement"]
        lines += [f"## From the recording: {demo['instance']} ({demo['frames']} frames)", "", demo["task"], ""]
        lines += [f"{n}. {s.get('application', '')}, {s.get('screen', '')}: {s.get('action', '')} (frame {s.get('frame', '?')})"
                  for n, s in enumerate(demo["steps"], 1)]
        lines += ["", f"Against the action trace: {score['also_named_from_frames']} of "
                      f"{score['click_targets_in_trace']} clicked labels are also named from the frames.", ""]
    return lines


def _videos(result: dict) -> list[str]:
    lines = []
    for demo in result["video"].get("from_files", []):
        score, at = demo["agreement"], demo["frame_seconds"]
        lines += [f"## From the video file: {demo['instance']} ({demo['frames']} frames of "
                  f"{demo['video_seconds']:g} s)", "", demo["task"], ""]
        for n, step in enumerate(demo["steps"], 1):
            frame = step.get("frame")
            when = f"{at[frame - 1]:g} s" if isinstance(frame, int) and 0 < frame <= len(at) else "time unknown"
            lines.append(f"{n}. {step.get('application', '')}, {step.get('screen', '')}: {step.get('action', '')} ({when})")
        lines += ["", f"Against the action trace: {score['also_named_from_frames']} of "
                      f"{score['click_targets_in_trace']} clicked labels are also named from the video."
                  + (f" Not named: {', '.join(score['not_named'])}." if score["not_named"] else ""), ""]
    return lines


def _score(result: dict) -> list[str]:
    score = result.get("evaluation")
    if not score:
        return []
    lines = ["## Checked against the dataset's labels afterwards", "",
             f"- {score['runs']} runs, put into {score['groups']} groups."]
    for name, key in (("task number", "by_task_number"), ("task template", "by_task_template")):
        if found := score.get(key):
            lines.append(f"- By {name}: {found['both']} of {found['pairs_grouped_together']} pairs grouped together "
                         f"share it (precision {found['precision']}); {found['both']} of "
                         f"{found['pairs_with_one_label']} pairs that share it were grouped (recall {found['recall']}).")
    for item in score.get("procedures", []):
        lines += ["", f"Against the dataset's written procedures, workflow {item['workflow']} ({item['runs']} runs):",
                  f"- {item['found_in_ours']} of {item['written_steps']} written steps name a button or field of ours; "
                  f"{item['our_steps_written_too']} of our {item['our_steps']} steps are written there; same order in "
                  f"{item['runs_in_the_same_order']} of {item['runs']} runs."]
        if item["ours_never_written"]:
            lines.append(f"- Only ours: {'; '.join(item['ours_never_written'])}.")
        for run, steps in sorted(item["missed"].items(), key=lambda m: _order(m[0]))[:2]:
            lines.append(f"- Missed in {run}: " + " / ".join(steps[:4]) + (f" (and {len(steps) - 4} more)" if len(steps) > 4 else ""))
    return lines + [""]


def _notes(result: dict) -> list[str]:
    note = result["video"]["note"]
    if note.startswith("video inference not tested"):
        note = ("no recording came with this trace, so no video was read for it; frames of three videos of the public "
                "demonstrations were read separately (docs/procedures.md)")
    return ([note[0].upper() + note[1:] + "."] if note else []) + [f"Warning: {w}." for w in result["warnings"]]


def text(result: dict) -> str:
    """The chosen workflow (the one seen most): the procedure first, then its runs and what was left out."""
    result = _safe(result)
    lines = ["# Procedure from recorded work", ""]
    demos, videos = result["video"].get("demos"), result["video"].get("from_files")
    if demos or videos:
        read = ["every run's action trace"]
        read += [f"key frames (screenshots taken at the actions) of {len(demos)} recordings"] if demos else []
        read += [f"frames taken from {len(videos)} video files"] if videos else []
        lines += [f"Read here: {', and '.join(read)}." + ("" if videos else " The video files were not read."), ""]
    by_id = {i["id"]: i for i in result["instances"]}
    if result["workflows"]:
        chosen = result["workflows"][0]
        elsewhere = frozenset(i for flow in _repeated(result) for i in flow["instances"])
        lines += _summary(chosen, by_id) + _workflow(chosen) \
            + _runs(chosen, by_id, result.get("gap_cap_s"), elsewhere) + _also(result)
    if len(result["workflows"]) < 2 and not result["video"].get("demos"):
        lines += _time(result) + _sources(result)
    lines += _score(result) + _notes(result)
    return "\n".join(lines) + "\n"


def appendix(result: dict) -> str:
    """Everything else: other workflows, what the screenshots showed, time and sources of every run."""
    result = _safe(result)
    lines = ["# Other workflows and detail", ""]
    lines += ["Workflow ids: " + "; ".join(f"{flow['id']} = {_title(flow)}" for flow in result["workflows"]) + ".", ""] \
        if result["workflows"] else []
    for flow in result["workflows"][1:]:
        lines += _workflow(flow)
    lines += _screens(result) + _videos(result) + _time(result) + _sources(result)
    return "\n".join(lines) + "\n"
