"""A state at the gap can itself say that nothing can be handed on there, whatever a person answers. At the start,
"not sent yet" is the very wait; at the end it means that nothing arrived."""

import unittest

from tests import test_stretch as gap

EITHER_END = ["Sent on?", "Sent on (tbc)", "Maybe sent on", "Sent on, to confirm", "Unconfirmed", "Cancelled",
              "Check failed", "Rejected by Ed", "Waiting for client approval",
              "Returned undelivered", "No show", "No-show", "Quote expired",
              "Deferred", "Postponed to Friday", "Sent to outside lab",
              "At the external tester", "With the subcontractor"]
AT_THE_END = ["Bounced", "Customer replied", "Not sent yet", "Will be sent", "Sending requested", "Pending"]
AT_THE_START = ["Sent to customer", "With the supplier", "On hold until 16:00", "Curing overnight", "Office closed", "Drying in the rack"]
THE_VERY_WAIT = ["Bounced - awaiting send", "Not sent yet", "Pending"]
PLAIN = ["Delivered to client", "Handed to the customer", "Shipped to client", "Sent to customer", "Lugged to Ed", "Handed to inspector", "Notes passed on", "Ticket done by Ed", "Knot tied"]


def renamed(first, second):
    given = gap.data()
    for record in given["record_samples"]:
        for event, state in zip(record["source_events"], (first, second, "Ed happy")):
            event["state"] = state
    return given


class StateSays(gap.Base):
    def head_of_every_page(self, given):
        first = self.run_tool(given)[1]
        pages = [first] + ([self.removal(given)[1]] if "stretch." in first else [])
        return [next(x for x in page.splitlines() if x.startswith("**")) for page in pages]

    def check(self, given, text):
        for head in self.head_of_every_page(given):
            self.assertNotRegex(head, r"(?i)end the wait|stop holding", text)
        if "stretch." in self.run_tool(given)[1]:
            said = self.removal(given)[1]
            if "A written rule" not in said:
                self.assertIn(f'The record itself says "{text}"', said)
                self.assertIn("Nothing is removed.", said)

    def test_no_end_to_the_wait_from_or_to_a_state_that_speaks_against_it(self):
        for text in EITHER_END:
            self.check(renamed("Stitched", text), text)
            self.check(renamed(text, "Lugged to Ed"), text)
        for text in AT_THE_END:
            self.check(renamed("Stitched", text), text)
        for text in AT_THE_START:
            self.check(renamed(text, "Lugged to Ed"), text)

    def test_what_is_only_the_wait_and_what_is_plain_still_end_in_a_removal(self):
        for text in THE_VERY_WAIT:
            self.assertIn(gap.END, self.removal(renamed(text, "Lugged to Ed"))[1], text)
        for text in PLAIN:
            self.assertIn(gap.END, self.removal(renamed("Stitched", text))[1], text)


class TheStepWasDone(gap.Base):
    def test_lay_says_until_what_and_the_removal_page_repeats_it(self):
        given = gap.data()
        page = self.run_tool(given)[1]
        self.assertIn('- lay: it just lay there until "Lugged to Ed" was done, though somebody was there and free, and could have '
                      'done it', page)
        self.assertIn('This rests on your answer that it lay there until "Lugged to Ed" was done', self.removal(given)[1])


class AnEndNobodyCanRead(gap.Base):
    def test_the_headline_says_only_what_holds_if_the_state_means_done(self):
        for end in ("Kunde hat storniert", "Lugged to Ed"):
            head = next(x for x in self.removal(renamed("Stitched", end))[1].splitlines() if x.startswith("**"))
            self.assertTrue(head.startswith(f'**If "Stitched" means that the work was ready and "{end}" that it was '
                                            "taken over: end the wait between them"), head)

    def test_only_the_end_nobody_can_read_stands_in_the_condition(self):
        given = gap.data()
        given["words"] = {"Lugged to Ed": "handed over"}
        page = self.run_tool(given)[1]
        if "stretch." in page:
            head = next(x for x in self.removal(given)[1].splitlines() if x.startswith("**"))
            self.assertTrue(head.startswith('**If "Stitched" means that the work was ready: end the wait'), head)
            self.assertNotIn("taken over", head)


class TheJsonSaysWhatItRestsOn(gap.Base):
    def rests_on(self, given, end):
        return self.removal(given)[2]["stretch"]["only_if_read_right"]

    def test_an_end_no_rule_reads_is_named_and_two_read_ends_leave_it_empty(self):
        self.assertEqual(["Stitched", "Kunde hat storniert"],
                         self.rests_on(renamed("Stitched", "Kunde hat storniert"), None))
        given = gap.data()
        given["words"] = {"Lugged to Ed": "handed over"}
        if "stretch." in self.run_tool(given)[1]:
            self.assertEqual(["Stitched"], self.rests_on(given, None))
        _, _, result = self.run_tool(gap.data())
        self.assertEqual([], result["stretch"]["only_if_read_right"])


if __name__ == "__main__":
    unittest.main()
