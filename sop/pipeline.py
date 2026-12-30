"""Events in, the result document out. No file or screen is touched here."""

from sop import clean, instances, procedure, segment, similar

SCHEMA_VERSION = "1.0"


def analyse(events: list, config: dict, *, video_tested: bool = False, intervals: bool = False) -> dict:
    """Each source (file) is its own recording with its own clock; runs are compared across all of them.

    Where the source names who acts, each person's events are cut into runs on their own: what one person does
    never interrupts another.
    """
    sources: dict = {}
    for event in events:
        sources.setdefault((event.source, event.who), []).append(event)
    found, dropped, gaps, rows, estimated, endless = [], [], [], [], False, 0
    for (source, who), own in sources.items():
        kept, doubled = clean.clean(own, config)
        # an action trace gives intervals, so a missing end is missing; the demonstrations give moments
        mixed = intervals and any(event.end is None for event in kept)
        timed, guessed = clean.timed(kept, config, mixed)
        part = segment.segment(timed, config)
        endless += sum(event.end is None for event in kept) if mixed else 0
        found += [run | ({"person": who} if who else {}) | ({"traced": True} if intervals else {})
                  for run in instances.build(part, mixed)]
        gaps += [gap | {"source": source} for gap in instances.idle_gaps(part, config, mixed)]
        dropped += doubled
        rows += part
        estimated = estimated or guessed
    ids = [run["id"] for run in found]
    for run in found:  # two people on one record are two runs, and evidence must say whose
        if ids.count(run["id"]) > 1 and run.get("person"):
            run["id"] = f"{run['id']} ({run['person']})"
    groups = similar.group(found, config)
    procedure.judge(groups, config)
    workflows = [procedure.procedure(members, [i for i in found if i not in members], config)
                 for members in groups if len(members) > 1]
    for number, flow in enumerate(workflows):  # the same steps on another subject are another procedure
        if flow["id"] in [other["id"] for other in workflows[:number]]:
            flow["id"] += f"-{number + 1}"
    for instance in found:
        for working in ("weights", "look", "seen", "traced"):
            instance.pop(working, None)
        instance["steps"] = [{k: v for k, v in step.items() if k != "text"} for step in instance["steps"]]
    warnings = [] if workflows else ["no two runs were alike enough to make a procedure"]
    named = sum(bool(event.who) for event in events)
    if not named and len({event.source for event in events}) == 1:
        warnings.append("the source names no person, so people cannot be told apart: if several worked at once, "
                        "one's work may show as an interruption of another's")
    elif 0 < named < len(events):
        warnings.append(f"{len(events) - named} of {len(events)} events name no person; they are read on their own")
    if nameless := segment.unread(rows):
        warnings.append(f"{nameless} of {len(rows)} events name no record that could be read (see record_pattern); "
                        "such runs may be joined or split wrongly")
    if renamed := sorted({step["event_id"].split("#")[0] for item in found for step in item["steps"]
                          if "#" in step["event_id"]}):
        warnings.append(f"different events share an id ({', '.join(renamed[:5])}); the later ones are marked #2")
    if estimated:
        warnings.append("the source gives moments, not intervals: active time is estimated from capped gaps")
    if endless:
        warnings.append(f"{endless} of {len(rows)} events give no end time: no duration is counted for them, so active "
                        "and elapsed times are at least what is shown, or not known")
    return {
        "schema_version": SCHEMA_VERSION,
        "instances": found,
        "workflows": workflows,
        "lookalikes": [i["id"] for i in found if i["status"] == "lookalike"],
        "removed_duplicates": dropped,
        "idle_gaps": gaps,
        "active_basis": "estimated" if estimated else "observed",
        "gap_cap_s": config["point_gap_cap_s"],
        "video": {"tested": video_tested,
                  "note": "" if video_tested else "video inference not tested: only the action trace was read"},
        "warnings": warnings,
    }
