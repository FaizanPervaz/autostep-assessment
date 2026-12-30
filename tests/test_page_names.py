"""A page names who said something, never an id or a path into the input."""

import contextlib
import copy
import io
import json
import re
import tempfile
import unittest
from pathlib import Path

from blockers import cli, shown_as

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = json.loads((ROOT / "fixtures" / "t1" / "business_context.json").read_text(encoding="utf-8"))


def shown(path, *options):
    """``(the page, what the screen said)`` of a run."""
    with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()) as said:
        cli.main([str(path), "--out", folder, *options])
        page = Path(folder, "t1.md")
        return page.read_text(encoding="utf-8") if page.exists() else "", said.getvalue()


def internal(text, data):
    """The ids and paths that stand in a text as a source."""
    ids = [n.get("id") for n in data.get("interview_notes") or [] if n.get("id")]
    found = [i for i in ids if re.search(rf"\({re.escape(i)}[,)]|\(note {re.escape(i)}\)|Note {re.escape(i)}[ :]|"
                                         rf"answering, {re.escape(i)}\b|while {re.escape(i)} says|says {re.escape(i)}:", text)]
    return found + re.findall(r"objectives\[\d+\]|interview_notes\[\d+\]|\(roles\.|\(policy\.", text)


class PageNamesTest(unittest.TestCase):
    def test_no_page_of_any_kept_input_shows_an_id_or_a_path_as_a_source(self):
        for path in sorted((ROOT / "cases" / "inputs").glob("*.json")) + [ROOT / "fixtures/t1/business_context.json"]:
            if path.name.endswith("_words.json"):
                continue
            words = path.with_name(path.stem + "_words.json")
            options = ["--vocabulary", str(words)] if words.exists() else []
            try:
                data = json.loads(path.read_text(encoding="utf-8-sig"))
            except ValueError:  # one kept input is broken on purpose
                continue
            for extra in ([], ["--answer", "wait_required.route=no"]):
                page, said = shown(path, *options, *extra)
                with self.subTest(input=path.name, answered=bool(extra)):
                    self.assertEqual(internal(page + said, data), [])

    def test_a_note_that_stands_above_a_question_is_named_by_its_speaker(self):
        data = copy.deepcopy(SAMPLE)
        data["policy"] = {}
        data["interview_notes"].append({"id": "n2", "speaker": "Lead", "note": "Edits must not go out before three."})
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder, "in.json")
            source.write_text(json.dumps(data), encoding="utf-8")
            page, said = shown(source)
        self.assertIn("Lead", page)
        self.assertEqual(internal(page + said, data), [])

    def test_a_quoted_note_keeps_its_own_words(self):
        said = 'Note (n2): "Ask (n2) about objectives."'
        self.assertEqual(shown_as.plain(said, {"n2": "Lead"}), 'Note (Lead): "Ask (Lead) about objectives."')


if __name__ == "__main__":
    unittest.main()
