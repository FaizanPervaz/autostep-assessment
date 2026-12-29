"""Adapter for WONDERBREAD demonstrations: a zip or a folder with one folder per demonstration.

Only the recorded ``trace`` of each demonstration is used. The files hold the task's wording and a written
procedure as labels; neither is read here, and the folder name (which carries the task number) is kept only as
the source path. Runs are numbered in the order they were recorded.
"""

import json
import re
import zipfile
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit

from sop import page as page_of
from sop.events import Event, InputError

_NUMBER = re.compile(r"#?\d{2,}(?:[.,]\d+)*")
# A target that only picks a value: numbers, or a list of month or weekday names from a date picker or menu.
_PICKED = re.compile(r"(?i)^(?:<number>|\d+|jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|"
                     r"sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?|mon|tue|wed|thu|fri|sat|sun|\W|\s)+$")
_SECRET = re.compile(r"\b(?:pass(?:word|code)?|secret|token|api.?key|card|cvv|cvc|pin)\b", re.I)


def load(path: Path | str, notes: list | None = None) -> list[Event]:
    """Every demonstration's events. What is left out is named in ``notes``: a file that is no trace, a
    demonstration with no action, and a copy of another one."""
    path, notes = Path(path), [] if notes is None else notes
    found = []
    for source, text in _traces(path):
        try:
            items = json.loads(text)["trace"]
            found.append((_started(items), source, items))
        except (ValueError, KeyError, TypeError, AttributeError):
            notes.append(f"{source} is not a demonstration trace and was left out")
    events, seen, number = [], {}, 0
    for _, source, items in sorted(found, key=lambda f: (f[0], f[1])):
        same = json.dumps(items, sort_keys=True)
        if same in seen:
            notes.append(f"{source} holds the same actions as {seen[same]} and is counted once")
            continue
        seen[same] = source
        own = _events(items, f"demo-{number + 1:02d}", source)
        if not own:
            notes.append(f"{source} holds no action and was left out")
            continue
        number += 1
        events += own
    if not events:
        raise InputError(f"no demonstration with an action found in {path.name}" if found
                         else f"no demonstration traces found in {path.name}")
    return events


def recording(path: Path | str, source: str) -> str:
    """The video file beside a trace, as a path inside the input; empty when there is none."""
    path, folder = Path(path), PurePosixPath(source).parent
    try:
        if path.is_dir():
            found = sorted((path / folder).glob("*.mp4"), key=lambda f: f.name)
            return (folder / found[0].name).as_posix() if found else ""
        with zipfile.ZipFile(path) as archive:
            return next((n for n in archive.namelist()
                         if n.endswith(".mp4") and PurePosixPath(n).parent == folder), "")
    except (OSError, zipfile.BadZipFile):
        return ""


def frames(path: Path | str, source: str, limit: int) -> list[bytes]:
    """Up to ``limit`` screenshots of one demonstration, spread over it, first and last included."""
    path, folder = Path(path), PurePosixPath(source).parent

    def read(name: str) -> str | bytes:
        if path.is_dir():
            return (path / name).read_bytes()
        return archive.read(name)

    archive = None
    try:
        archive = None if path.is_dir() else zipfile.ZipFile(path)
        items = json.loads(read(source).decode("utf-8"))["trace"]
        names = [(folder / "screenshots" / PurePosixPath(i["data"]["path_to_screenshot"]).name).as_posix()
                 for i in items if i.get("type") == "state" and i["data"].get("path_to_screenshot")]
        if len(names) > limit:
            names = [names[round(n * (len(names) - 1) / (limit - 1))] for n in range(limit)]
        images = []
        for name in names:
            try:
                images.append(read(name))
            except (OSError, KeyError):
                continue
        return images
    except (OSError, KeyError, ValueError, zipfile.BadZipFile):
        return []
    finally:
        if archive:
            archive.close()


def _is_trace(name: str) -> bool:
    leaf = PurePosixPath(name).name
    return leaf.endswith(".json") and not leaf.startswith(("[", "SOP", "."))


def _traces(path: Path):
    """``(source path inside the input, text)`` of every trace file. Label files are never opened."""
    try:
        if path.is_dir():
            # Sorted by the written path: path objects sort without regard to case on Windows and with it elsewhere.
            for file in sorted(path.rglob("*.json"), key=lambda f: f.relative_to(path).as_posix()):
                if _is_trace(file.name):
                    yield file.relative_to(path).as_posix(), file.read_text(encoding="utf-8")
            return
        with zipfile.ZipFile(path) as archive:
            for name in sorted(archive.namelist()):
                if _is_trace(name):
                    yield name, archive.read(name).decode("utf-8")
    except (OSError, zipfile.BadZipFile, UnicodeError) as error:
        raise InputError(f"cannot read {path.name}: {type(error).__name__}") from None


def _started(items) -> str:
    return min((str(i["data"].get("timestamp", "")) for i in items if isinstance(i, dict)), default="")


def _seconds(data: dict) -> float:
    if isinstance(data.get("secs_from_start"), (int, float)):
        return float(data["secs_from_start"])
    moment = datetime.fromisoformat(data["timestamp"])
    # A clock time with no zone is taken as it stands, not as this machine's local time.
    return (moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)).timestamp()


def _clean(text: str, length: int = 60) -> str:
    text = " ".join(str(text or "").split())
    return _NUMBER.sub("<number>", text)[:length]


def _target(data: dict) -> tuple[str, dict]:
    element = data.get("element_attributes") or {}
    element = element.get("element", element) if isinstance(element, dict) else {}
    for name in ("text", "label", "placeholder"):
        if _clean(element.get(name)) not in ("", "undefined", "null"):
            return _clean(element[name]), element
    tag = str(element.get("tag") or "")
    return ({"input": "an input field", "textarea": "a text box", "select": "a list"}.get(tag, "the page")), element


_FIELDS = ("input", "textarea", "select")


def _events(items: list, record: str, source: str) -> list[Event]:
    """One event per thing the person did. Clicking into a field and typing there is one step.

    The recorder keeps the last element it saw for typed text, which is wrong once the person has moved on, so
    typing belongs to a field only when it follows a click into one.
    """
    out, screen, field, last_state = [], {}, None, {}
    first_page = next((str(i["data"].get("html") or "") for i in items if i.get("type") == "state"), "")
    for index, item in enumerate(items):
        data = item.get("data") or {}
        if item.get("type") == "state":
            page = _page(data)
            if out:
                out[-1] = replace(out[-1], after=page if page != out[-1].text else "")
            screen = last_state = data
            continue
        kind = data.get("type")
        if kind not in ("mouseup", "keystroke", "keypress"):
            continue  # scrolling and key releases change no record
        parts = [p.strip() for p in str(screen.get("tab") or "").split(" / ") if p.strip()]
        app = parts[-1] if len(parts) > 1 else str(screen.get("active_application_name") or "unknown application")
        page = _page(screen)
        # A page titled with nothing but a number is the record's own page.
        where = page if re.search(r"[A-Za-z]", page.replace("<number>", "")) else "the record's page"
        common = {"id": f"{record}-{index}", "app": app, "url": _address(screen.get("url")), "record": record,
                  "source": source, "text": page, "when": str(data.get("timestamp") or "")}
        start = _seconds(data)
        target, element = _target(data)
        if kind == "keystroke":
            if field is not None:
                previous = out[field[0]]
                name = field[1]
                out[field[0]] = replace(previous, end=start, action=f"enter a value in {name}".lower(),
                                        title=f'Enter a value in "{name}" on {previous.text or app}',
                                        value=previous.value + _key(data, element))
            else:
                out.append(Event(start=start, end=None, action="type text", parameter=True, value=_key(data, element),
                                 title=f"Type text on {where} (the click log does not say into which field)", **common))
            continue
        field = None
        if kind == "keypress":
            key = str(data.get("key") or "").removeprefix("Key.")
            out.append(Event(start=start, end=None, action=f"press {key}".lower(), title=f"Press {key} on {where}",
                             **common))
            continue
        tag = str(element.get("tag") or "").lower()
        if tag in _FIELDS:
            name, how = next(((_clean(element[k]), "click log") for k in ("label", "placeholder")
                              if _clean(element.get(k)) not in ("", "undefined", "null")), ("", ""))
            if not name:
                name, how = page_of.field_name(str(screen.get("html") or ""), str(element.get("xpath") or ""))
            name = _clean(name) or target
            field = (len(out), name)
            out.append(Event(start=start, end=None, action=f"click {name}".lower(), parameter=True, field=name,
                             field_source=how, title=f'Click the "{name}" field on {where}', **common))
        else:
            picks = bool(_PICKED.match(target))
            said = (f"Click a part without a label on {where}" if target == "the page"
                    else f"Pick a value on {where}" if picks else f'Click "{target}" on {where}')
            out.append(Event(start=start, end=None, action=f"click {target}".lower(), parameter=picks,
                             title=said, **common))
    if out:
        seen = page_of.outcome(str(last_state.get("html") or ""), first_page)
        final = _page(last_state)
        out[-1] = replace(out[-1], outcome=(f'the page "{final}"' + (f": {seen}" if seen else "")) if final else seen)
    return out


def _page(state: dict) -> str:
    return _clean(str(state.get("tab") or "").split(" / ")[0])


def _address(url) -> str:
    """The path alone, numbers as <id>, without query or encoded state: what stays true on another system."""
    path = urlsplit(str(url or "")).path
    parts = path.split("/")
    cut = next((n for n, part in enumerate(parts) if len(part) > 40), len(parts))
    return "/".join("<id>" if part.isdigit() else part for part in parts[:cut])


def _key(data: dict, element: dict) -> str:
    """The typed characters, left out for anything that looks like a secret."""
    if str(element.get("type")).lower() == "password" or _SECRET.search(f"{element.get('label')} {element.get('placeholder')}"):
        return ""
    return _typed(str(data.get("key") or ""))


_KEY = re.compile(r"'(.)'|\"(.)\"|Key\.(\w+)")


def _typed(recorded: str) -> str:
    """The recorder writes each key as ``'a'`` or ``Key.space``; this is the text they made."""
    if not _KEY.search(recorded):
        return recorded
    text = ""
    for single, double, named in _KEY.findall(recorded):
        text = text[:-1] if named == "backspace" else text + (" " if named == "space" else single or double)
    return text
