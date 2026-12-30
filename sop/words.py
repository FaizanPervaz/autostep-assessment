"""Plain words for a step, taken from what the screens of the runs have in common."""

import re
from collections import Counter

RECORD = "<record>"
_WORD = re.compile(rf"{RECORD}|\w[\w'-]*")


# What a screen or an action says when a step did not work. A list never ends: what differs from the other runs is
# quoted too, whatever it says.
FAILED = re.compile(r"(?i)\b(failed|failure|fails|error|rejected|declined|denied|refused|invalid|unavailable|"
                    r"could not|couldn't|unable to|timed out)\b")


def template(text: str, record: str) -> str:
    """The screen text with the record it is about replaced."""
    return text.replace(record, RECORD) if record else text


def shared(texts: list[str]) -> list[str]:
    """The words that at least half of the texts hold, in the order of the most typical text."""
    split = [_WORD.findall(t) for t in texts if t]
    if not split:
        return []
    count = Counter(w for words in split for w in {w.lower() for w in words})
    often = {w for w, n in count.items() if 2 * n >= len(split)}
    typical = max(split, key=lambda words: (sum(w.lower() in often for w in words), -len(words)))
    return [w for w in typical if w.lower() in often]


def past(action: str) -> str:
    return action + ("d" if action.endswith("e") else "ed")


def title(action: str, app: str, texts: list[str]) -> str:
    words = [w for w in shared(texts) if w.lower() not in (action, past(action))]
    if len(set(texts)) == 1 and len(words) > 3:  # one screen says it all: quote it
        return " ".join([action.capitalize(), f'"{texts[0]}"', "in", app])
    return " ".join([action.capitalize(), *words, "in", app]) if words else f"{action.capitalize()} in {app}"


def check(action: str, texts: list[str]) -> str:
    """What shows the step worked: a screen that reports the action as done. None shown: empty."""
    for text in texts:
        if past(action) in (w.lower() for w in _WORD.findall(text)):
            return f'the screen reads "{text}"'
    return ""
