"""The one shape every adapter returns."""

from dataclasses import dataclass


class InputError(ValueError):
    """The input cannot be used; the message says what to change."""


@dataclass(frozen=True)
class Event:
    id: str
    start: float
    end: float | None  # None: the source gives a moment, not an interval
    app: str
    action: str
    text: str = ""
    url: str = ""
    record: str = ""  # a record the source itself names
    source: str = ""  # file the event came from
    combined: str = ""  # the action as recorded, when one event named several
    title: str = ""  # the step in words, when the adapter knows what was acted on
    value: str = ""  # what was entered
    after: str = ""  # the page shown afterwards, when it changed
    parameter: bool = False  # enters or picks a value: how the value was set is not what the work is
    field: str = ""  # the field a value was entered in, and where its name was found
    field_source: str = ""
    outcome: str = ""  # on the last action of a run: what the screen showed afterwards
    when: str = ""  # wall clock of the action, as recorded
    who: str = ""  # the person or machine that acted, when the source names one
    status: str = ""  # what the source says of how the action went
