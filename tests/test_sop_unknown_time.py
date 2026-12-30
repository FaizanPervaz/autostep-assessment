"""A time that is not known is said once, never as "at least not known s"."""

import unittest

from sop import report


class UnknownTimeTest(unittest.TestCase):
    def test_an_unknown_time_takes_no_at_least_and_no_unit(self):
        run = {"id": "r1", "status": "complete", "active_s": None, "elapsed_s": None, "at_least": True,
               "interruptions": []}
        said = "\n".join(report._time({"active_basis": "observed", "instances": [run], "removed_duplicates": [],
                                       "idle_gaps": []}))
        self.assertIn("r1: complete, active not known of not known", said)
        self.assertNotIn("at least not known", said)
        self.assertNotIn("not known s", said)
        known = dict(run, active_s=5, elapsed_s=8)
        said = "\n".join(report._time({"active_basis": "observed", "instances": [known], "removed_duplicates": [],
                                       "idle_gaps": []}))
        self.assertIn("active at least 5 s of at least 8 s", said)


if __name__ == "__main__":
    unittest.main()
