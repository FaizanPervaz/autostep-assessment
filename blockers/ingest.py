"""Read and check the input file. Nothing here interprets it."""

import json
from pathlib import Path

from common import overrides, schema

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "schemas" / "t1_input.schema.json"


class InputError(ValueError):
    """The input cannot be used; the message says why, without printing its content."""


def check(data):
    problems = schema.validate(data, json.loads(SCHEMA_PATH.read_text(encoding="utf-8")))
    if problems:
        raise InputError("input does not fit schemas/t1_input.schema.json: " + "; ".join(problems[:10]))
    names = [entry["record"] for entry in data["record_samples"]]
    if len(names) != len(set(names)):
        raise InputError("input has the same record twice in record_samples")
    return data


def load(path, sets=()):
    """The input as a dict, with any --set changes applied, checked against the schema."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except OSError as failure:
        raise InputError(f"cannot read {path}: {failure.strerror}") from None
    except UnicodeDecodeError:
        raise InputError(f"{path} is not UTF-8 text") from None
    except ValueError as failure:
        raise InputError(f"{path} is not valid JSON: {failure}") from None
    check(data)
    try:
        return check(overrides.apply(data, sets))
    except overrides.OverrideError as failure:
        raise InputError(str(failure)) from None
