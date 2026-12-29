"""The example results in examples/ are what the command writes today. Run time and Python version are left out.

After a deliberate change of the output, renew them with:  python -m tests.test_examples
"""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from blockers import cli

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "fixtures" / "t1" / "business_context.json"
FILES = {"t1.json": "t1.json", "t1.md": "t1.md", "t1_details.md": "t1_details.md",
         "scenarios.json": "t1_scenarios.json"}  # written by the command -> name in examples/


def fresh() -> dict:
    """name in examples/ -> text, from a real run of the command on the sample."""
    with tempfile.TemporaryDirectory() as folder:
        with contextlib.redirect_stdout(io.StringIO()):
            code = cli.main([str(SAMPLE), "--out", folder])
        if code:
            raise RuntimeError(f"the command exits {code} on the sample")
        written = {kept: (Path(folder) / name).read_text(encoding="utf-8") for name, kept in FILES.items()}
    result = json.loads(written["t1.json"])
    result["run"] |= {"duration_s": None, "python": None}  # differ from machine to machine
    written["t1.json"] = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    return written


class ExampleTest(unittest.TestCase):
    def test_the_examples_are_what_the_command_writes(self):
        for name, text in fresh().items():
            path = ROOT / "examples" / name
            self.assertTrue(path.exists(), f"examples/{name} is missing")
            self.assertEqual(path.read_text(encoding="utf-8"), text,
                             f"examples/{name} is out of date: python -m tests.test_examples")


if __name__ == "__main__":
    for name, text in fresh().items():
        (ROOT / "examples" / name).write_text(text, encoding="utf-8", newline="\n")
        print("wrote", f"examples/{name}")
