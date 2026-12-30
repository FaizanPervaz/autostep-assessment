"""A page asks at most three things in all: words, facts, figures and questions (the brief).

``asked`` counts them from the page as a reader meets them; ``python -m tests.test_asked_count`` prints how many
pages of each set ask how much. The same thing asked in two places counts once.
"""

import collections
import contextlib
import io
import json
import re
import tempfile
import unittest
from pathlib import Path

from blockers import cli

ROOT = Path(__file__).resolve().parents[1]
MOST = 3
_OPTION = re.compile(r'--(word|answer|set) (?:"([^"]*)"|(\S+))')


def asked(page: str, result: dict) -> set:
    """``{(kind, what)}`` with kind word, fact, figure or question."""
    found = set()
    for line in page.splitlines():
        text = line.strip()
        if text.startswith("python -m blockers "):
            for flag, quoted, bare in _OPTION.findall(text):
                name, _, value = (quoted or bare).rpartition("=")
                if value in ("?", "waiting outside"):  # an answer already given asks nothing
                    kind = {"word": "word", "answer": "fact", "set": "figure"}[flag]
                    found.add((kind, name.split("@")[0]))
        elif proposed := re.match(r"Is economics\.(\w+) = ", text):
            found.add(("figure", f"economics.{proposed[1]}"))
        elif text.startswith('"words": {'):
            found |= {("word", state) for state in json.loads("{" + text + "}")["words"]}
        elif text.startswith("What was it for "):
            found.add(("question", "the stretch"))
    _, mark, rest = page.partition("## Ask before acting")
    numbered = len(re.findall(r"(?m)^\d+\. ", rest.split("\n## ")[0])) if mark else 0
    for question in (result.get("questions") or [])[:numbered]:
        how = str(question.get("answer_with"))
        if how.startswith("--set "):
            found.add(("figure", how.split()[1].split("=")[0]))
        elif question["id"] == "q-decision":
            if not any(kind == "fact" for kind, _ in found):  # otherwise it is one of the facts of the line
                found.add(("fact", "the decision"))
        else:
            found.add(("question", question["id"]))
    return found


def pages(options: list):
    """``(name, page, result)`` of the sample, the other businesses and the open scenarios."""
    inputs = [ROOT / "fixtures/t1/business_context.json",
              *sorted(p for p in (ROOT / "cases/inputs").glob("*.json") if not p.stem.endswith("_words")),
              *sorted((ROOT / "scenarios/open").glob("*/input.json"))]
    with tempfile.TemporaryDirectory() as temp:
        for number, path in enumerate(inputs):
            out = Path(temp) / str(number)
            words = path.with_name(f"{path.stem}_words.json")
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                code = cli.main([str(path), "--out", str(out), *options,
                                 *(["--vocabulary", str(words)] if words.exists() else [])])
            if code == 0:
                name = path.parent.name if path.stem == "input" else path.stem
                yield name, (out / "t1.md").read_text(encoding="utf-8"), json.loads(
                    (out / "t1.json").read_text(encoding="utf-8"))


class AskedCount(unittest.TestCase):
    def test_the_counter_counts_each_thing_once(self):
        page = ('    python -m blockers "i" --out "o" --set "economics.a=?" --set "economics.b=null" '
                '--word "Held=waiting outside" --answer "work_done.K-1@ab12=?"\n'
                'What was it for K-1 between "a" and "b": somebody was working on it?\n'
                '## Ask before acting\n\n1. The question above.\n2. How many?\n3. Any more?\n')
        result = {"questions": [{"id": "q-decision", "answer_with": "the decision above"},
                                {"id": "q-a", "answer_with": "--set economics.a=<number>"},
                                {"id": "q-more", "answer_with": "tell us"}]}
        self.assertEqual({("figure", "economics.a"), ("word", "Held"), ("fact", "work_done.K-1"),
                          ("question", "the stretch"), ("question", "q-more")}, asked(page, result))

    def test_no_page_of_any_set_asks_more_than_three_things(self):
        over = {(column, name): len(asked(page, result))
                for column, options in (("rules", []), ("model", ["--reader", "replay"]))
                for name, page, result in pages(options) if len(asked(page, result)) > MOST}
        self.assertEqual({}, over)


class UnreadSentenceTest(unittest.TestCase):
    def test_a_page_never_points_at_the_line_for_words_the_line_does_not_hold(self):
        wrong = []
        for column, options in (("rules", []), ("model", ["--reader", "replay"])):
            for name, page, result in pages(options):
                unread = len(result["unread_states"])
                held = sum(kind == "word" for kind, _ in asked(page, result))
                if unread and held < unread and "Say what they mean with the line below" in page:
                    wrong.append((column, name, held, unread))
        self.assertEqual([], wrong)


if __name__ == "__main__":
    for column, options in (("rules", []), ("model", ["--reader", "replay"])):
        counts, kinds, total = collections.Counter(), collections.Counter(), 0
        for name, page, result in pages(options):
            things = asked(page, result)
            counts[len(things)] += 1
            total += 1
            if len(things) > MOST:
                kinds.update(kind for kind, _ in things)
        print(f"{column}: {total} pages, over {MOST}: {sum(v for k, v in counts.items() if k > MOST)}; "
              f"asked -> pages {dict(sorted(counts.items()))}; kinds on the pages over: {dict(kinds)}")
