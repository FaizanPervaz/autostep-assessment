"""A live run asks the model once and finds the reply again on the next run. The same input and the same reply must
give the same page and the same answer tag, whether the reply is fresh, found again or a stored one."""

import contextlib
import io
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from blockers import cli
from blockers.readers import claude, replay

OPEN = Path(__file__).resolve().parent.parent / "scenarios/open"
ASKED = ("O035", "O043", "O050")  # the gap question comes on these with the words read by a model


def fake_model(system: str, prompt: str, shape: dict) -> tuple:
    """The model of a live run: it answers with the reply recorded for this question, as a first call would."""
    kept = replay.find(replay.FOLDER, f"{claude.MODEL}\n{system}", shape, prompt)
    return kept["reply"], {"model": kept["model"], "tokens": 100, "cost_usd": 0.01}


def run(sid: str, folder: str, reader: str, *options: str) -> tuple[dict, str]:
    with mock.patch.object(claude, "call", side_effect=fake_model), contextlib.redirect_stdout(io.StringIO()):
        cli.main([str(OPEN / sid / "input.json"), "--out", folder, "--reader", reader, *options])
    pages = "".join(Path(folder, name).read_text(encoding="utf-8") for name in ("t1.md", "t1_details.md"))
    pages = pages.replace(folder, "OUT").replace(f'--reader "{reader}"', "--reader R")
    return json.loads(Path(folder, "t1.json").read_text(encoding="utf-8")), pages


class LiveReaderTest(unittest.TestCase):
    def test_a_fresh_reply_a_found_one_and_a_stored_one_give_the_same_page_and_tag(self):
        for sid in ASKED:
            with tempfile.TemporaryDirectory() as live, tempfile.TemporaryDirectory() as stored:
                first, fresh = run(sid, live, "claude")
                second, found = run(sid, live, "claude")
                third, replayed = run(sid, stored, "replay")
                self.assertEqual((first["reader"]["tokens"], second["reader"]["tokens"]), (200, 0), sid)
                self.assertEqual(first["stretch"]["tag"], second["stretch"]["tag"], sid)
                self.assertEqual(first["stretch"]["tag"], third["stretch"]["tag"], sid)
                when = lambda page: re.sub(r"reply of \d{4}-\d\d-\d\d", "reply of D", page)
                self.assertEqual(when(fresh), when(found), sid)
                self.assertEqual(when(found), when(replayed), sid)

    def test_the_answer_typed_after_a_fresh_run_counts(self):
        for sid in ASKED:
            with tempfile.TemporaryDirectory() as live:
                tag = run(sid, live, "claude")[0]["stretch"]["tag"]
                result, page = run(sid, live, "claude", "--answer", f"stretch.{tag}=lay", "--answer", f"required.{tag}=no")
                self.assertEqual((result["stretch"]["tag"], result["stretch"]["lapsed"]), (tag, False), sid)
                self.assertNotIn("does not count", page, sid)


if __name__ == "__main__":
    unittest.main()
