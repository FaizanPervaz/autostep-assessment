"""Stored replies, found by the hash of the prompt, the schema and the sentences; the file names the model."""

import hashlib
import json
from datetime import date
from pathlib import Path

FOLDER = Path(__file__).resolve().parents[2] / "fixtures" / "t1" / "replay"


def key(system: str, schema: dict, prompt: str) -> str:
    return hashlib.sha256("\n".join([system, json.dumps(schema, sort_keys=True), prompt]).encode("utf-8")).hexdigest()


def find(folder: Path, system: str, schema: dict, prompt: str) -> dict | None:
    for path in sorted(Path(folder).glob(f"{key(system, schema, prompt)[:24]}--*.json"), key=lambda p: p.name):
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
    return None


def keep(folder: Path, system: str, schema: dict, prompt: str, reply: dict, usage: dict) -> None:
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    name = "".join(c if c.isalnum() or c in "-." else "_" for c in usage["model"])[:60]
    record = {"model": usage["model"], "recorded": date.today().isoformat(), "tokens": usage["tokens"],
              "detail": usage.get("detail"), "cost_usd": usage["cost_usd"], "reply": reply}
    (folder / f"{key(system, schema, prompt)[:24]}--{name}.json").write_text(
        json.dumps(record, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
