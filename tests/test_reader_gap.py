"""With a model's reading a run must not get less far than without it: where the reader's page only asks whether a
wait is required, and that answer alone may clear nothing, the one question about the gap is asked."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from blockers import cli

OPEN = Path(__file__).resolve().parent.parent / "scenarios/open"


def run(sid: str, *options: str) -> tuple[dict, str]:
    with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
        cli.main([str(OPEN / sid / "input.json"), "--out", folder, "--reader", "replay", *options])
        return (json.loads(Path(folder, "t1.json").read_text(encoding="utf-8")),
                Path(folder, "t1.md").read_text(encoding="utf-8"))


class ReaderGapTest(unittest.TestCase):
    def test_the_gap_question_comes_where_the_words_were_read_by_a_model(self):
        for sid in ("O035", "O043"):
            result, page = run(sid)
            self.assertEqual(result["reader"]["name"], "replay", sid)
            self.assertIn("stretch", result, sid)
            self.assertIn(f"stretch.{result['stretch']['tag']}=?", page, sid)

    def test_its_two_answers_end_in_the_advice(self):
        tag = run("O035")[0]["stretch"]["tag"]
        _, page = run("O035", "--answer", f"stretch.{tag}=lay", "--answer", f"required.{tag}=no")
        self.assertIn("This rests on your answer that none of these requires the wait", page)
        self.assertIn('**End the wait between', page)


if __name__ == "__main__":
    unittest.main()
