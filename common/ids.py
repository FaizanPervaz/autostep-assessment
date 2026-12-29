"""Stable ids: the same cause at the same step keeps its id when amounts, names or records change."""

import hashlib


def finding_id(cause_type, step):
    return "f-" + hashlib.sha256(f"{cause_type}|{step}".encode("utf-8")).hexdigest()[:8]
