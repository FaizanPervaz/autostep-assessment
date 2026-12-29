"""What the stored page says about an element a person acted on, and about the screen a run ended on."""

import html
import re

_ID = re.compile(r"@id=['\"]([^'\"]+)['\"]")


def _text(fragment: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]*>", " ", fragment)).split())


def field_name(page: str, xpath: str) -> tuple[str, str]:
    """``(name, where it was found)`` of the field at ``xpath``; ``("", "")`` when the page does not say."""
    found = _ID.search(xpath or "")
    if not page or not found:
        return "", ""
    ident = re.escape(html.escape(found[1], quote=True))
    label = re.search(rf"<label[^>]*\bfor=\"{ident}\"[^>]*>(.*?)</label>", page, re.S)
    if label and _text(label[1]):
        return _text(label[1])[:40], "page label"
    tag = re.search(rf"<[a-z]+\b[^>]*\bid=\"{ident}\"[^>]*>", page)
    if tag:
        for attribute in ("aria-label", "placeholder", "title", "name"):
            value = re.search(rf"\b{attribute}=\"([^\"]+)\"", tag[0])
            if value and _text(value[1]):
                return _text(value[1])[:40], f"page attribute {attribute}"
    return "", ""


def _messages(page: str) -> list[str]:
    found = re.findall(r"<[a-z]+[^>]*\bclass=\"[^\"]*success[^\"]*\"[^>]*>(.{0,300}?)</div>", page or "", re.S)
    return [text for text in map(_text, found) if text]


def outcome(page: str, before: str = "") -> str:
    """What can be seen on the screen a run ended on: a success message that was not there at the start,
    else a table of results."""
    new = [message for message in _messages(page) if message not in _messages(before)]
    if new:
        return f'the message "{new[0][:80]}" is shown'
    if len(re.findall(r"<tr\b", page or "")) >= 3:
        return "a table of results is shown"
    return ""
