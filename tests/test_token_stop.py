"""--max-tokens: no scenario starts without room, what is done is kept, what is missing is said."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from harness import scenarios as runner


def scenario(folder, name):
    (folder / name).mkdir(parents=True)
    (folder / name / "truth.json").write_text(json.dumps({"stratum": "D", "kind": "habit"}), encoding="utf-8")
    (folder / name / "input.json").write_text("{}", encoding="utf-8")


class TokenStop(unittest.TestCase):
    def run_with(self, limit, per_call=5_000, fail=False, count=6):
        self.addCleanup(setattr, runner, "one_run", runner.one_run)
        asked = []

        def stand_in(path, out, options):
            out.mkdir(parents=True, exist_ok=True)
            asked.append(path.name)
            if not fail:
                for half in ("a", "b"):  # the two calls of the reader, stored as it stores them
                    (out / "reader_replies").mkdir(exist_ok=True)
                    (out / "reader_replies" / f"{half}.json").write_text(json.dumps({"tokens": per_call}),
                                                                         encoding="utf-8")
            reader = {"fallback": "no usable answer" if fail else None, "tokens": 0 if fail else 2 * per_call}
            return {"verdict": "right", "wrong": [], "unchecked": []}, {"reader": reader}

        runner.one_run = stand_in
        with tempfile.TemporaryDirectory() as temp:
            folder, out, said = Path(temp) / "in", Path(temp) / "out", io.StringIO()
            for number in range(count):
                scenario(folder, f"S{number}")
            with contextlib.redirect_stdout(said):
                code = runner.main(["--folder", str(folder), "--out", str(out), "--reader", "claude",
                                    "--max-tokens", str(limit)])
            kept = json.loads((out / "results.json").read_text(encoding="utf-8"))
        return code, asked, kept, said.getvalue()

    def test_it_stops_before_the_call_that_has_no_room_and_says_what_is_missing(self):
        code, asked, kept, said = self.run_with(36_000)
        self.assertEqual((0, ["S0", "S1", "S2"]), (code, asked))
        self.assertEqual(3, len(kept))
        self.assertIn("3 of 6 scenarios are MISSING", said)
        self.assertIn("30,000 of 36,000", said)

    def test_no_room_for_one_means_no_call(self):
        _, asked, kept, said = self.run_with(10_000)
        self.assertEqual(([], []), (asked, kept))
        self.assertIn("6 of 6 scenarios are MISSING", said)

    def test_a_call_that_failed_still_counts_against_the_limit(self):
        _, asked, _, _ = self.run_with(40_000, fail=True)
        self.assertEqual(2, len(asked))

    def test_with_room_for_all_nothing_is_missing(self):
        _, asked, _, said = self.run_with(1_000_000)
        self.assertEqual(6, len(asked))
        self.assertNotIn("MISSING", said)


if __name__ == "__main__":
    unittest.main()
