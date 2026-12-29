"""Events in, the result document out. No file or screen is touched here."""

from sop import clean, instances, procedure, segment, similar

SCHEMA_VERSION = "1.0"


def analyse(events: list, config: dict, *, video_tested: bool = False) -> dict:
    """Each source (file) is its own recording with its own clock; runs are compared across all of them."""
    sources: dict = {}
    for event in events:
        sources.setdefault(event.source, []).append(event)
    found, dropped, gaps, rows, estimated = [], [], [], [], False
    for source, own in sources.items():
        kept, doubled = clean.clean(own, config)
        timed, guessed = clean.timed(kept, config)
        part = segment.segment(timed, config)
        found += instances.build(part, config)
        gaps += [gap | {"source": source} for gap in instances.idle_gaps(part, config)]
        dropped += doubled
        rows += part
        estimated = estimated or guessed
    groups = similar.group(found, config)
    procedure.judge(groups, config)
    workflows = [procedure.procedure(members, [i for i in found if i not in members], config)
                 for members in groups if len(members) > 1]
    for instance in found:
        instance.pop("weights", None)
        instance["steps"] = [{k: v for k, v in step.items() if k != "text"} for step in instance["steps"]]
    warnings = [] if workflows else ["no two runs were alike enough to make a procedure"]
    if nameless := segment.unread(rows):
        warnings.append(f"{nameless} of {len(rows)} events name no record that could be read (see record_pattern); "
                        "such runs may be joined or split wrongly")
    if renamed := sorted({step["event_id"].split("#")[0] for item in found for step in item["steps"]
                          if "#" in step["event_id"]}):
        warnings.append(f"different events share an id ({', '.join(renamed[:5])}); the later ones are marked #2")
    if estimated:
        warnings.append("the source gives moments, not intervals: active time is estimated from capped gaps")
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
