"""Adapter for WONDERBREAD demonstrations: a zip or a folder with one folder per demonstration.

Only the recorded ``trace`` of each demonstration is used. The files hold the task's wording and a written
procedure as labels; neither is read here, and the folder name (which carries the task number) is kept only as
the source path. Runs are numbered in the order they were recorded.
"""

import json
import re
import zipfile
from dataclasses import replace
from datetime import datetime
from pathlib import Path, PurePosixPath

from sop.events import Event, InputError

_NUMBER = re.compile(r"#?\d{2,}(?:[.,]\d+)*")
# A target that only picks a value: numbers, or a list of month or weekday names from a date picker or menu.
_PICKED = re.compile(r"(?i)^(?:<number>|\d+|jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|"
                     r"sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?|mon|tue|wed|thu|fri|sat|sun|\W|\s)+$")
_SECRET = re.compile(r"pass|secret|token|key|card|cvv|pin", re.I)


def load(path: Path | str) -> list[Event]:
    path = Path(path)
    found = []
    for source, text in _traces(path):
        try:
            data = json.loads(text)
            items = data["trace"]
            found.append((_started(items), source, items))
        except (ValueError, KeyError, TypeError):
            raise InputError(f'{source} is not a demonstration trace (it needs a "trace" list)') from None
    if not found:
        raise InputError(f"no demonstration traces found in {path.name}")
    events = []
    for number, (_, source, items) in enumerate(sorted(found, key=lambda f: (f[0], f[1])), 1):
        events += _events(items, f"demo-{number:02d}", source)
    if not events:
        raise InputError(f"the traces in {path.name} hold no actions")
    return events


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
            for file in sorted(path.rglob("*.json")):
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
    return datetime.fromisoformat(data["timestamp"]).timestamp()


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


def _events(items: list, record: str, source: str) -> list[Event]:
    """One event per thing the person did; what they typed into one field is one step."""
    out, screen, typed = [], {}, None
    for index, item in enumerate(items):
        data = item.get("data") or {}
        if item.get("type") == "state":
            page = _page(data)
            if out and page and page != out[-1].text:
                out[-1] = replace(out[-1], after=page)
            elif out:
                out[-1] = replace(out[-1], after="")
            screen = data
            continue
        kind = data.get("type")
        if kind not in ("mouseup", "keystroke", "keypress"):
            continue  # scrolling and key releases change no record
        parts = [p.strip() for p in str(screen.get("tab") or "").split(" / ") if p.strip()]
        app = parts[-1] if len(parts) > 1 else str(screen.get("active_application_name") or "unknown application")
        page = _page(screen)
        start = _seconds(data)
        common = {"id": f"{record}-{index}", "app": app, "url": _address(screen.get("url")),
                  "record": record, "source": source, "text": page}
        if kind == "keystroke":
            target, element = _target(data)
            if typed and typed[0] == (target, page):
                previous = out[typed[1]]
                out[typed[1]] = replace(previous, end=start, value=previous.value + _key(data, element))
                continue
            typed = ((target, page), len(out))
            out.append(Event(start=start, end=None, action=f"type into {target}".lower(),
                             title=f'Type into "{target}" on {page or app}', value=_key(data, element), parameter=True,
                             **common))
            continue
        typed = None
        if kind == "mouseup":
            target, element = _target(data)
            picks = str(element.get("tag")).lower() in ("input", "textarea", "select", "option") \
                or bool(_PICKED.match(target))
            out.append(Event(start=start, end=None, action=f"click {target}".lower(),
                             title=f'Click "{target}" on {page or app}', parameter=picks, **common))
        else:
            key = str(data.get("key") or "").removeprefix("Key.")
            out.append(Event(start=start, end=None, action=f"press {key}".lower(),
                             title=f"Press {key} on {page or app}", **common))
    return out


def _page(state: dict) -> str:
    return _clean(str(state.get("tab") or "").split(" / ")[0])


def _address(url) -> str:
    """Without the query and without encoded state: what a person would recognise."""
    parts = str(url or "").split("?")[0].split("/")
    cut = next((n for n, part in enumerate(parts) if n > 2 and len(part) > 40), len(parts))
    return "/".join(parts[:cut])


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
