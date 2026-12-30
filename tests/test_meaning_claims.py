"""A page says what a sentence means (asks for the wait, two rules, sets a time) only where it clearly holds; of
every other sentence it says that it cannot tell."""

import contextlib
import io
import json
import re
import tempfile
import unittest
from pathlib import Path

from blockers import cli, stretch

ROOT = Path(__file__).resolve().parents[1]
CLAIMS = re.compile(r"asks for (?:this|the) wait|asks for it\b(?! at once)|speaks of the wait|may ask for|"
                    r"says two things|Two rules meet|sets a time|holds work back,")
NEUTRAL = "We cannot tell whether this sentence is about this wait"
SENTENCES = [
    "No finished cut sits waiting to be reviewed", "Never hold an edit", "Edits are reviewed for quality",
    "The reviewer is busy in the mornings", "A lead must know about every review", "Reviews are recorded in the book",
    "Cuts that are reviewed get a sticker", "We keep the review queue tidy", "Somebody checks the room",
    "Sign-off matters to our clients", "Waiting is not allowed", "The edit should be good before anyone sees it",
    "We hate it when a ready edit waits for review", "Ready edits used to wait for the reviewer",
    "Clients dislike a review that keeps them waiting", "The reviewer waits for ready edits with coffee",
    "A ready edit that waits for review is a lost sale", "Do not let a ready edit wait for review",
    "Until last year the review queue was on paper", "Before the review, edits are exported",
    "Hold the review meeting on the edit suite", "No reviewer waits; edits do",
    "Ready edits go to the reviewer before the coordinator forgets", "Review work is held in high regard here",
]


def pages(sentence):
    """The sample business with one more sentence in the policy, the goals or the notes."""
    base = json.loads((ROOT / "fixtures/t1/business_context.json").read_text(encoding="utf-8"))
    for place in ("policy", "objective", "note"):
        data = json.loads(json.dumps(base))
        if place == "policy":
            data["policy"]["extra_rule"] = sentence
        elif place == "objective":
            data["objectives"] = [*(data.get("objectives") or []), sentence]
        else:
            data["interview_notes"].append({"id": "x1", "speaker": "Owner", "note": sentence})
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "in.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                cli.main([str(path), "--out", temp])
            yield place, (Path(temp) / "t1.md").read_text(encoding="utf-8")


def holds(sentence) -> bool:
    """The sample's wait: it ends at 16:00 with the coordinator's batch."""
    return stretch.clearly_holds(sentence, {"to_time": "16:00", "from_time": "09:00",
                                            "to": "Coordinator batch routes to Jo"})


class Meaning(unittest.TestCase):
    def test_no_meaning_is_claimed_for_a_sentence_that_does_not_clearly_hold(self):
        wrong = []
        for sentence in SENTENCES:
            for place, page in pages(sentence):
                for line in page.splitlines():
                    if sentence.rstrip(".") in line and CLAIMS.search(line) and not holds(sentence):
                        wrong.append((place, sentence, CLAIMS.search(line)[0]))
        self.assertEqual([], sorted(set(wrong)))

    def test_of_a_sentence_it_cannot_place_the_page_says_so(self):
        said = [page for s in SENTENCES if not holds(s) for _, page in pages(s) if f'"{s}"' in page.split("Details:")[0]
                and "Ask the lead" in page]
        self.assertTrue(said)
        # Neutral either way: "we cannot tell ...", or "... whether this step is meant, only you can say".
        for page in said:
            line = next(x for x in page.splitlines() if "Ask the lead" in x)
            self.assertFalse(CLAIMS.search(line), line)
        self.assertTrue(any("annot tell whether this sentence is about this wait" in page for page in said))

    def test_the_engines_own_cue_words_make_no_claim_the_rule_does_not_back(self):
        words = json.loads((ROOT / "config/vocabulary.json").read_text(encoding="utf-8"))
        cues = [c for key in ("requirement_phrases", "schedule_phrases", "wait_cues") for c in words[key]]
        sentences = [f"Ready edits {cue} review" for cue in cues] + ["A ready edit is never sent twice"]
        wrong = [(place, s, CLAIMS.search(line)[0]) for s in sentences if not holds(s) for place, page in pages(s)
                 for line in page.splitlines() if s in line and CLAIMS.search(line)]
        self.assertEqual([], wrong[:5])

    def test_a_sentence_that_clearly_holds_is_still_called_what_it_is(self):
        _, page = next(pages("Edits wait until the lead has looked"))
        self.assertNotIn(NEUTRAL, page)


if __name__ == "__main__":
    unittest.main()
