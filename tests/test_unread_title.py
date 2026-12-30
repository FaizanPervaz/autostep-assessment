"""A stretch that begins at a state nobody can read may be work: the page says it is unexplained, not held."""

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
        titles = [f["title"] for f in result["findings"] if f["cause"]["type"] == "unknown"]
        self.assertEqual(titles, ["The time before being made ready is not explained"])


if __name__ == "__main__":
    unittest.main()
