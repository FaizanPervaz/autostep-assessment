"""Doubled events out, compound actions split, and time counted only once."""

import re
from dataclasses import replace

from sop.events import Event


def clean(events: list[Event], config: dict) -> tuple[list[Event], list[dict]]:
    """``(events in time order, what was dropped and why)``.

    The same action at the same moment on the same screen is one action, whatever id it carries.
    """
    seen, ids, kept, dropped = {}, {}, [], []
    for event in sorted(events, key=lambda e: (e.start, e.end if e.end is not None else e.start)):
        key = (event.app.lower(), event.action.lower(), event.start, event.end, event.text, event.url)
        if key in seen:
            dropped.append({"event_id": event.id, "same_as": seen[key], "start_s": event.start,
                            "reason": "same action, time and screen"})
            continue
        seen[key] = event.id
        if event.id in ids:  # one name for two different events: evidence must still point at one
            ids[event.id] += 1
            event = replace(event, id=f"{event.id}#{ids[event.id]}")
        else:
            ids[event.id] = 1
        kept.extend(split(event, config))
    return kept, dropped


def split(event: Event, config: dict) -> list[Event]:
    """Two actions named at once are two steps of one interval; the interval is counted once (see ``union``)."""
    pattern = "|".join(re.escape(s) for s in config["compound_separators"])
    parts = [p.strip() for p in re.split(pattern, event.action, flags=re.I) if p.strip()]
    together = event.action.lower() if len(parts) > 1 else ""
    return [replace(event, action=part.lower(), combined=together) for part in parts] or [event]


def union(spans: list[tuple[float, float]]) -> float:
    """Seconds covered by the spans, overlaps counted once."""
    total, reached = 0.0, None
    for start, end in sorted(spans):
        if reached is None or start > reached:
            total, reached = total + end - start, end
        elif end > reached:
            total, reached = total + end - reached, end
    return total


def timed(events: list[Event], config: dict, mixed: bool = False) -> tuple[list[tuple[Event, float]], bool]:
    """Each event with its end. A source that gives moments only gets the gap to the next one, capped: an estimate.
    Where the source gives ends and one is missing, none is made up: that event counts no time."""
    cap, estimated, out = config["point_gap_cap_s"], False, []
    for number, event in enumerate(events):
        end = event.end
        if end is None and mixed:
            end = event.start
        elif end is None:
            later = next((e.start for e in events[number + 1:] if e.start > event.start), None)
            end, estimated = event.start + min(cap, later - event.start if later is not None else 0), True
        out.append((event, end))
    return out, estimated
