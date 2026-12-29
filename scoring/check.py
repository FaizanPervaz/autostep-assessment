"""Run the first tool on the ten inputs with a written truth and print each verdict."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

from scoring.score import score

ROOT = Path(__file__).resolve().parent.parent


def run(name, out):
    source = ROOT / ("fixtures/t1" if name == "business_context" else "cases/inputs") / f"{name}.json"
    words = source.with_name(f"{name}_words.json")
    extra = ["--vocabulary", str(words)] if words.exists() else []
    subprocess.run([sys.executable, "-m", "blockers", str(source), *extra, "--out", str(out)], cwd=ROOT,
                   capture_output=True, check=True)
    return (json.loads(source.read_text(encoding="utf-8")),
            json.loads((ROOT / "scoring/truths" / f"{name}.json").read_text(encoding="utf-8")),
            json.loads((out / "t1.json").read_text(encoding="utf-8")),
            (out / "t1.md").read_text(encoding="utf-8"), (out / "t1_details.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        for path in sorted((ROOT / "scoring/truths").glob("*.json")):
            found = score(*run(path.stem, Path(folder) / path.stem))
            print(path.stem, found["verdict"])
            for w in found["wrong"]:
                print("   WRONG", w["rule"], "|", w["why"], "|", w["sentence"][:150])
            for line in found["unchecked"]:
                print("   unchecked |", line[:150])
