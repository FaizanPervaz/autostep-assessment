"""What must hold on any system: Python 3.11 syntax, any console, any working folder, the same bytes out."""

import ast
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import tokenize
import unittest
from pathlib import Path

from sop import ingest_wonderbread

ROOT = Path(__file__).resolve().parents[1]
SOURCES = [p for p in ROOT.rglob("*.py") if not {"out", ".venv"} & set(p.relative_to(ROOT).parts)]
TOOLS = [("blockers", "fixtures/t1/business_context.json"), ("sop", "fixtures/t2/activity_trace.json"),
         ("sop", "fixtures/t2/wonderbread")]


def run(tool, given, out, cwd, **env):
    command = [sys.executable, "-B", "-m", tool, str(given), "--out", str(out)]
    return subprocess.run(command, cwd=cwd, capture_output=True, env=os.environ | {"PYTHONPATH": str(ROOT)} | env)


def results(out: Path) -> dict:
    """Every file written, without what differs from run to run by design."""
    found = {}
    for path in sorted(out.rglob("*"), key=lambda p: p.relative_to(out).as_posix()):
        if path.suffix == ".json":
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                data.pop("run", None)
            found[path.relative_to(out).as_posix()] = json.dumps(data, sort_keys=True)
        elif path.is_file():
            found[path.relative_to(out).as_posix()] = [line for line in path.read_bytes().split(b"\n")
                                                       if b"uration" not in line]
    return found


class Syntax(unittest.TestCase):
    def test_every_file_parses_as_python_3_11(self):
        for path in SOURCES:
            ast.parse(path.read_text(encoding="utf-8"), str(path), feature_version=(3, 11))

    @unittest.skipUnless(hasattr(tokenize, "FSTRING_START"), "3.11 refuses these by itself")
    def test_no_f_string_needs_3_12(self):
        """Inside an f-string 3.11 allows neither its own quote nor a backslash."""
        for path in SOURCES:
            quotes, depth = [], 0
            for token in tokenize.tokenize(io.BytesIO(path.read_bytes()).readline):
                if token.type == tokenize.FSTRING_START:
                    mark = token.string.lstrip("rRfFbB")
                    self.assertFalse(mark in quotes, f"{path.name}:{token.start[0]} reuses its quote")
                    quotes.append(mark)
                elif token.type == tokenize.FSTRING_END:
                    quotes.pop()
                elif quotes and token.type == tokenize.STRING:
                    self.assertFalse(token.string[-1] in quotes[-1] or "\\" in token.string,
                                     f"{path.name}:{token.start[0]} needs 3.12")


class AnyMachine(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.there = Path(folder.name) / "a folder with spaces é"
        self.there.mkdir()

    def test_an_ascii_console_another_folder_and_a_path_with_spaces(self):
        for number, (tool, given) in enumerate(TOOLS):
            done = run(tool, ROOT / given, self.there / f"out {number} é", self.there,
                       PYTHONIOENCODING="ascii", PYTHONUTF8="0")
            self.assertEqual(0, done.returncode, done.stderr[-400:])
            self.assertNotIn(b"Traceback", done.stderr)

    def test_the_same_result_whatever_the_hash_seed(self):
        """Nothing may follow the order of a set."""
        for number, (tool, given) in enumerate(TOOLS):
            seen = []
            for seed in ("1", "2", "3"):
                out = self.there / f"{number}-{seed}"
                self.assertEqual(0, run(tool, ROOT / given, out, ROOT, PYTHONHASHSEED=seed).returncode)
                seen.append(results(out))
            self.assertEqual(seen[0], seen[1], given)
            self.assertEqual(seen[0], seen[2], given)

    def test_windows_and_unix_line_ends_in_the_input_give_the_same_result(self):
        for number, (tool, given) in enumerate(TOOLS[:2]):
            text = (ROOT / given).read_text(encoding="utf-8")
            seen = []
            for name, end in (("unix", "\n"), ("windows", "\r\n")):
                path = self.there / f"{number}{name}" / Path(given).name
                path.parent.mkdir()
                path.write_bytes(text.replace("\n", end).encode("utf-8"))
                self.assertEqual(0, run(tool, path, path.parent / "out", ROOT).returncode)
                seen.append(results(path.parent / "out"))
            self.assertEqual(*seen)

    def test_output_files_use_unix_line_ends(self):
        for number, (tool, given) in enumerate(TOOLS):
            out = self.there / f"lf{number}"
            run(tool, ROOT / given, out, ROOT)
            for path in out.rglob("*"):
                if path.is_file():
                    self.assertNotIn(b"\r", path.read_bytes(), path.name)

    def test_the_tools_write_nothing_into_the_checkout(self):
        copy = self.there / "checkout"
        shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns(".git", "out", "__pycache__", ".venv"))
        before = sorted(p.relative_to(copy).as_posix() for p in copy.rglob("*"))
        for number, (tool, given) in enumerate(TOOLS):
            done = run(tool, copy / given, self.there / f"outside{number}", copy, PYTHONPATH=str(copy))
            self.assertEqual(0, done.returncode, done.stderr[-400:])
        self.assertEqual(before, sorted(p.relative_to(copy).as_posix() for p in copy.rglob("*")))

    def test_names_in_the_one_command_have_the_case_of_the_files(self):
        """Windows forgives a wrong capital; Linux does not."""
        have = {p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*")}
        for node in ast.walk(ast.parse((ROOT / "run.py").read_text(encoding="utf-8"))):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) \
                    and node.value.startswith(("fixtures/", "cases/", "config/")):
                self.assertIn(node.value, have)

    def test_a_clock_time_without_a_zone_does_not_depend_on_the_machine(self):
        self.assertEqual(3600.0, ingest_wonderbread._seconds({"timestamp": "1970-01-01T01:00:00"}))


if __name__ == "__main__":
    unittest.main()
