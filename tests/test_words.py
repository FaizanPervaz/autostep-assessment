"""Suggested words with a stand-in model: what is applied, what is only listed, and what happens without one."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from blockers import words
from blockers.readers import claude
from blockers.vocabulary import Vocabulary

DATA = {"record_samples": [{"record": "A-1", "source_events": [
    {"id": "e1", "state": "Zorbled"}, {"id": "e2", "state": "Glazed"}, {"id": "e3", "state": "Huh"}]}]}


def stand_in(*answers):
    def call(system, prompt, shape):
        return {"words": list(answers)}, {"model": "stand-in", "tokens": 1, "cost_usd": 0.0}
    return call


class Words(unittest.TestCase):
    def suggest(self, call):
        with tempfile.TemporaryDirectory() as folder:
            return words.suggest(DATA, Vocabulary(DATA), "claude", Path(folder), call)[0]

    def test_only_sure_words_go_into_the_file_and_the_rest_is_listed(self):
        found = self.suggest(stand_in({"state": "Zorbled", "class": "ready", "sure": True},
                                      {"state": "Glazed", "class": "own_step", "step": "glaze", "sure": True},
                                      {"state": "Huh", "class": "approved", "sure": False}))
        made = words.vocabulary_file(found, DATA)
        known = Vocabulary(DATA | {"vocabulary": {"flow": made["flow"], "conditions": made["conditions"]}})
        self.assertEqual(["ready", "glaze", "unmapped"], [known.classify(s) for s in ("Zorbled", "Glazed", "Huh")])
        self.assertEqual(["ready", "glaze"], known.states[:2])
        self.assertEqual(3, len(made["suggestions"]))

    def test_an_answer_outside_the_list_is_unknown(self):
        found = self.suggest(stand_in({"state": "Zorbled", "class": "delete_it", "sure": True}))
        self.assertEqual({"unknown"}, {w["class"] for w in found})
        self.assertFalse(any(w["sure"] for w in found))

    def test_without_a_stored_reply_or_a_login_one_sentence_and_exit_2(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "in.json"
            path.write_text(json.dumps(DATA), encoding="utf-8")
            said = io.StringIO()
            with contextlib.redirect_stderr(said), contextlib.redirect_stdout(io.StringIO()):
                code = words.main([str(path), "--reader", "replay", "--out", folder])
        self.assertEqual((2, 1), (code, said.getvalue().strip().count("\n") + 1))

    def test_the_command_is_refused_by_name_when_signed_out(self):
        def call(*given):
            raise claude.ReaderError("signed out")
        with self.assertRaises(claude.ReaderError):
            self.suggest(call)


if __name__ == "__main__":
    unittest.main()
