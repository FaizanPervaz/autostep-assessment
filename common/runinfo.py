"""What a run took. The core calls no model and no connector, so those are zero by construction."""

import platform
import time


def run_block(started_monotonic):
    return {
        "duration_s": round(time.monotonic() - started_monotonic, 3),
        "python": platform.python_version(),
        "model": None,
        "tokens": 0,
        "connectors": [],
        "cost_usd": 0.0,
        "cost_basis": "local computation only; no paid service is called",
    }
