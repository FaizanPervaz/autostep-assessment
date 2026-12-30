"""What a page calls a source: the person or the policy, never an id or a path into the input.

The result and the details keep the ids, which is how evidence is traced. A page read by a person names who
said it. Only places where a source stands as the source are changed: a note's own words are quoted and left alone.
"""

import re


def of(result: dict) -> dict:
    """``{id or path: what a page calls it}`` for the notes, roles and goals of a result."""
    context = result.get("context") or {}
    found = {}
    for i, note in enumerate(context.get("notes") or []):
        who = str(note.get("speaker") or "").strip() or "no name given"
        for source in (note.get("id"), f"interview_notes[{i}]"):
            if source:
                found[str(source)] = who
    return found


def plain(text: str, known: dict) -> str:
    """``text`` with each source named as a person would name it."""
    for source, name in sorted(known.items(), key=lambda item: -len(item[0])):
        mark = re.escape(source)
        # "n2 (Lead)" says the person already; "(n2, Lead)" and "(n2)" stand for them.
        text = re.sub(rf"(?<![\w\[\]-]){mark} \({re.escape(name)}\)", lambda _: name, text)
        text = re.sub(rf"\({mark}, {re.escape(name)}\)", lambda _: f"({name})", text)
        text = re.sub(rf"(?<=\(note ){mark}(?=\))|(?<=\(){mark}(?=[,)])|(?<=Note ){mark}(?=[ :])|"
                      rf"(?<=Read before answering, ){mark}(?=[ :])|(?<=, while ){mark}(?= says)",
                      lambda _: name, text)
    text = re.sub(r"\binterview_notes\[\d+\]", "a note", text)
    text = re.sub(r"\bobjectives\[(\d+)\]", lambda m: f"goal {int(m[1]) + 1}", text)
    text = re.sub(r"(?<=\()roles\.([^()]+?)(?=[,)])", r"role \1", text)
    return re.sub(r"(?<=\()policy\.([\w-]+)(?=[,)])", lambda m: f"policy, {m[1].replace('_', ' ')}", text)
