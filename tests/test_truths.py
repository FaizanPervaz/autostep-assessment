"""The written truths of the open businesses: each matches its hash, and every correction is said everywhere."""

import hashlib
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OPEN = ROOT / "scenarios" / "open"


def read(path: Path) -> str:
    """The text with plain line ends, as it was hashed, whatever a checkout made of them."""
    return path.read_text(encoding="utf-8")


class TruthsTest(unittest.TestCase):
    def test_every_open_business_matches_its_hash(self):
        listed = dict(line.split()[::-1] for line in read(OPEN / "sha256.txt").splitlines() if line.strip())
        folders = sorted(p.name for p in OPEN.iterdir() if p.is_dir())
        self.assertEqual(sorted(listed), folders)
        for name in folders:
            text = read(OPEN / name / "input.json") + read(OPEN / name / "truth.json")
            self.assertEqual(hashlib.sha256(text.encode("utf-8")).hexdigest(), listed[name], name)

    def test_what_was_corrected_is_the_same_in_the_truths_the_list_and_the_readme(self):
        marked = {p.parent.name for p in OPEN.glob("*/truth.json") if "corrected" in json.loads(read(p))}
        named = set(re.findall(r"(?m)^\| (O\d+) \|", read(ROOT / "scenarios" / "CORRECTIONS.md")))
        self.assertEqual(marked, named)
        said = re.search(r"(\d+) of the 65 truths were corrected", " ".join(read(ROOT / "README.md").split()))
        self.assertEqual(int(said[1]), len(marked))


if __name__ == "__main__":
    unittest.main()
