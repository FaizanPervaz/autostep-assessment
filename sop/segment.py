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


def segment(timed: list[tuple[Event, float]], config: dict) -> list[tuple[str, Event, float]]:
    """``(record, event, end)`` in time order.

    An event that names no record goes with the record last seen at the same address, else with the event just
    before it when there was no pause, else it stands alone.
    """
    pattern = re.compile(config["record_pattern"])
    by_url, out = {}, []
    for event, end in timed:
        record = record_of(event, pattern) or by_url.get(event.url, "")
        if not record and out and event.start - out[-1][2] <= config["idle_gap_s"]:
            record = out[-1][0]
        record = record or f"unnamed-{event.id}"
        if event.url:
            by_url[event.url] = record
        out.append((record, event, end))
    return out
