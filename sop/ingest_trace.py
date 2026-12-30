"""Adapter for an action trace in JSON: ``{"events": [{event_id, start_s, end_s?, app, action, ...}]}``."""

import json
import math
from pathlib import Path

from sop.events import Event, InputError


def load(path: Path | str, person_fields: list | tuple = ()) -> list[Event]:
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except OSError as error:
        raise InputError(f"cannot read {path.name}: {type(error).__name__}") from None
    except ValueError as error:
        raise InputError(f"{path.name} is not valid JSON ({error})") from None
    rows = data.get("events") if isinstance(data, dict) else None
    if not isinstance(rows, list) or not rows:
        raise InputError(f'{path.name} needs a non-empty "events" list')
    return [_event(row, number, path.name, person_fields) for number, row in enumerate(rows, 1)]


def _event(row, number: int, source: str, person_fields) -> Event:
    where = f"{source}, event {number}"
    if not isinstance(row, dict):
        raise InputError(f"{where} is not an object")
    for name in ("event_id", "app", "action"):
        if not isinstance(row.get(name), str) or not row[name].strip():
            raise InputError(f'{where} needs a text "{name}"')
    start, end = row.get("start_s"), row.get("end_s")
    if not _number(start) or end is not None and (not _number(end) or end < start):
        raise InputError(f'{where} needs a number "start_s" and, if given, an "end_s" not before it')
    return Event(row["event_id"].strip(), start, end, row["app"].strip(), row["action"].strip(),
                 str(row.get("screen_text") or ""), str(row.get("url") or ""), str(row.get("record_hint") or ""), source,
                 who=next((str(row[name]).strip() for name in person_fields if row.get(name)), ""),
                 status=str(row.get("status") or row.get("result") or "").strip())


def _number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
