"""A stretch that begins at a state nobody can read may be work: nothing is claimed of it, and the record is shown as read."""

import unittest

from blockers import causes, economics, report


def job(name, *events):
    return {"record": name, "source_events": [{"id": f"{name}-{i}", "time": at, "system": "s", "state": state}
                                              for i, (at, state) in enumerate(events)]}


class UnreadTitleTest(unittest.TestCase):
    def test_an_unexplained_stretch_claims_no_holding(self):
        data = {"record_samples": [job("a", ("08:30", "Parcel weighed in"), ("09:45", "Ready"), ("09:50", "Approved")),
                                   job("b", ("08:35", "Parcel weighed in"), ("09:50", "Ready"), ("09:55", "Approved"))]}
        result = report.analyse(data, causes.analyse(data), economics.read(data))
        self.assertEqual(result["findings"], [])
        page = report.page(result) + report.details(result, [])
        self.assertNotIn("holds work", page)
        self.assertIn("a, not judged (1 state unread)", page)


if __name__ == "__main__":
    unittest.main()
