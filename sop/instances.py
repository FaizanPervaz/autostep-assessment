"""One run of a task: its steps, its time, what interrupted it."""

from sop.clean import union


def build(rows: list[tuple], mixed: bool = False) -> list[dict]:
    """Instances in order of their first event. Active time is the union of their own intervals."""
    found: dict[str, list] = {}
    for position, (record, event, end) in enumerate(rows):
        found.setdefault(record, []).append((position, event, end))
    out = []
    for record, items in found.items():
        if record.startswith("unnamed-") and _inside_another(found, record):
            continue  # it interrupted another run: kept there as an interruption, not as a run of a task
        start, stop = items[0][1].start, max(end for _, _, end in items)
        active = union([(event.start, end) for _, event, end in items])
        interruptions = _interruptions(rows, items)
        others = union([(e.start, end) for r, e, end in rows if r != record and start <= e.start and end <= stop])
        out.append({
            "id": record,
            "steps": [_step(e, end) | ({"end_s": None} if mixed and e.end is None else {}) for _, e, end in items],
            "started": next((e.when for _, e, _ in items if e.when), ""),
            "start_s": start, "end_s": stop, "active_s": _round(active), "elapsed_s": _round(stop - start),
            "idle_s": _round(max(0.0, stop - start - active - others)),
            "interruptions": interruptions,
            "active_basis": "estimated" if not mixed and any(event.end is None for _, event, _ in items) else "observed",
            **({"at_least": True} if mixed and any(event.end is None for _, event, _ in items) else {}),
            # no event of the run says when it ended: nothing about how long is known
            **({"active_s": None, "elapsed_s": None, "idle_s": None}
               if mixed and all(event.end is None for _, event, _ in items) else {}),
        })
    return out


_OPTIONAL = ("combined", "title", "after", "parameter", "value", "field", "field_source", "outcome", "status")


def _step(event, end) -> dict:
    return {"app": event.app, "action": event.action.lower(), "event_id": event.id, "start_s": event.start,
            "end_s": end, "source": event.source, "text": event.text, "url": event.url.split("?")[0],
            **{name: getattr(event, name) for name in _OPTIONAL if getattr(event, name)}}


def _inside_another(found: dict, record: str) -> bool:
    first, last = found[record][0][0], found[record][-1][0]
    return any(items[0][0] < first and last < items[-1][0]
               for other, items in found.items() if other != record and not other.startswith("unnamed-"))


def _named(record: str, event) -> str:
    return f"work in {event.app} that names no record" if record.startswith("unnamed-") else record


def _interruptions(rows, items) -> list[dict]:
    """Work on something else between two events of this instance."""
    out = []
    for (before, earlier, earlier_end), (after, later, _) in zip(items, items[1:]):
        between = rows[before + 1:after]
        if between:
            out.append({"after_event": earlier.id, "resumed_event": later.id, "from_s": earlier_end,
                        "to_s": later.start, "by": sorted({_named(r, e) for r, e, _ in between}),
                        "events": list(dict.fromkeys(e.id for _, e, _ in between))})
    return out


def idle_gaps(rows: list[tuple], config: dict, mixed: bool = False) -> list[dict]:
    """Pauses of the whole recording longer than the configured gap."""
    out, reached, last = [], None, None
    unsure = False  # the event before has no end, so how long nothing happened is not known
    for _, event, end in rows:
        if reached is not None and event.start - reached > config["idle_gap_s"] and not unsure:
            out.append({"after_event": last, "before_event": event.id, "seconds": _round(event.start - reached)})
        if reached is None or end >= reached:
            reached, last, unsure = end, event.id, mixed and event.end is None
    return out


def _round(value: float):
    return int(value) if value == int(value) else round(value, 3)
