"""One call of the signed-in ``claude`` command line: no tools, no project files, the input on standard input.

No key is read or asked for. This sends the records, roles, policy and notes to Anthropic; the default sends nothing.
"""

import json
import shutil
import subprocess
import tempfile

MODEL = "claude-opus-5-6"
EFFORT = "medium"
TIMEOUT_S = 240


class ReaderError(RuntimeError):
    """The model did not answer; the message says why, in a few words."""


def call(system: str, prompt: str, schema: dict) -> tuple[dict, dict]:
    program = shutil.which("claude")
    if not program:
        raise ReaderError("the claude command line is not installed")
    command = [program, "-p", "--model", MODEL, "--effort", EFFORT, "--tools", "", "--strict-mcp-config",
               "--setting-sources", "", "--no-session-persistence", "--disable-slash-commands",
               "--system-prompt", system, "--json-schema", json.dumps(schema), "--output-format", "json"]
    with tempfile.TemporaryDirectory() as empty:  # nothing of a project is read
        try:
            done = subprocess.run(command, input=prompt, capture_output=True, text=True, encoding="utf-8",
                                  errors="replace", cwd=empty, timeout=TIMEOUT_S)
        except subprocess.TimeoutExpired:
            raise ReaderError(f"no answer within {TIMEOUT_S} s") from None
        except OSError as failure:
            raise ReaderError(f"the command could not be started: {type(failure).__name__}") from None
    try:
        outer = json.loads(done.stdout)
    except ValueError:
        raise ReaderError("no usable answer (signed out, or a limit reached)") from None
    reply = outer.get("structured_output")
    if outer.get("is_error") or not isinstance(reply, dict):
        raise ReaderError("no usable answer (signed out, or a limit reached)")
    used = outer.get("usage") or {}
    detail = {name: used.get(name, 0) for name in ("input_tokens", "cache_creation_input_tokens",
                                                   "cache_read_input_tokens", "output_tokens")}
    return reply, {"model": ", ".join(outer.get("modelUsage") or {}) or MODEL, "tokens": sum(detail.values()),
                   "detail": detail, "cost_usd": outer.get("total_cost_usd", 0.0)}
