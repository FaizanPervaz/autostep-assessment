"""Which events belong to one run of a task: the record they work on."""

import re
from urllib.parse import urlsplit

from sop.events import Event


def record_of(event: Event, pattern: re.Pattern) -> str:
    """The record the source names, else the first record-like token on the screen or in the address."""
    if event.record:
        return event.record
    for text in (event.text, urlsplit(event.url).path):
        if found := pattern.search(text):
            return found[0]
    return ""


def unread(rows: list[tuple]) -> int:
    """How many events belong to a run whose record could not be read."""
    return sum(record.startswith("unnamed-") for record, _, _ in rows)


def segment(timed: list[tuple[Event, float]], config: dict) -> list[tuple[str, Event, float]]:
    """``(record, event, end)`` in time order.

    An event that names no record goes with the record last seen at the same address. Else it goes with the event
    just before it, without a pause, when it is in an application that run already used or is an action that
    carries work on (pasting, saving). Else it stands alone, so a chat in between is not part of the task.
    """
    pattern = re.compile(config["record_pattern"])
    carries_on = set(config["carries_on"])
    by_url, apps, out = {}, {}, []
    for event, end in timed:
        record = record_of(event, pattern) or by_url.get(event.url, "")
        if not record and out and event.start - out[-1][2] <= config["idle_gap_s"]:
            previous = out[-1][0]
            if event.app in apps[previous] or event.action.lower() in carries_on:
                record = previous
        record = record or f"unnamed-{event.id}"
        if event.url:
            by_url[event.url] = record
        apps.setdefault(record, set()).add(event.app)
        out.append((record, event, end))
    return out
