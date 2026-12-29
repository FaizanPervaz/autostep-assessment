"""Events in, the result document out. No file or screen is touched here."""

from sop import clean, instances, procedure, segment, similar

SCHEMA_VERSION = "1.0"


def analyse(events: list, config: dict, *, video_tested: bool = False) -> dict:
    kept, dropped = clean.clean(events, config)
    timed, estimated = clean.timed(kept, config)
    rows = segment.segment(timed, config)
    found = instances.build(rows, config)
    groups = similar.group(found, config)
    procedure.judge(groups, config)
    workflows = [procedure.procedure(members, [i for i in found if i not in members], config)
                 for members in groups if len(members) > 1]
    for instance in found:
        instance["steps"] = [{k: v for k, v in step.items() if k != "text"} for step in instance["steps"]]
    warnings = [] if workflows else ["no two runs were alike enough to make a procedure"]
    if nameless := segment.unread(rows):
        warnings.append(f"{nameless} of {len(rows)} events name no record that could be read (see record_pattern); "
                        "such runs may be joined or split wrongly")
    if estimated:
        warnings.append("the source gives moments, not intervals: active time is estimated from capped gaps")
    return {
        "schema_version": SCHEMA_VERSION,
        "instances": found,
        "workflows": workflows,
        "lookalikes": [i["id"] for i in found if i["status"] == "lookalike"],
        "removed_duplicates": dropped,
        "idle_gaps": instances.idle_gaps(rows, config),
        "active_basis": "estimated" if estimated else "observed",
        "video": {"tested": video_tested,
                  "note": "" if video_tested else "video inference not tested: only the action trace was read"},
        "warnings": warnings,
    }
