"""The smallest change for a cause, tried in one order: question, delete, simplify, accelerate, automate.

The first rung that removes the cause is chosen. Costs that nobody has stated are unknown, not guessed.
"""

RUNGS = ("question", "delete", "simplify", "accelerate", "automate")


def _known(value, basis: str) -> dict:
    return {"value": value, "basis": basis}


UNKNOWN = {"value": None, "basis": "unknown"}


def _ladder(chosen: str, reasons: dict) -> list:
    found = []
    for rung in RUNGS:
        verdict = "chosen" if rung == chosen else "first step" if RUNGS.index(rung) < RUNGS.index(chosen) else "not needed"
        found.append({"rung": rung, "verdict": verdict, "reason": reasons[rung]})
    return found


def _owner(roles: dict) -> str:
    """Who can approve a change of the rule: the lead if the business names one."""
    return next((name for name in roles if name.lower() in ("lead", "owner", "manager", "head")), "process owner")


def _batch(cause: dict) -> str | None:
    """The hour of the batch, when the evidence itself calls the hand-over that ended the wait a batch."""
    at = cause.get("wait_ended_at")
    said = [e for e in cause.get("evidence") or [] if e.get("time") == at and e.get("system") != "interview"]
    return at if at and any("batch" in str(e.get("fact")).lower() for e in said) else None


def plan(cause: dict, data: dict, do: str, noun: str) -> dict:
    """The ladder, the one next step and its cost for one cause of part A."""
    kind, step = cause.get("cause_type"), str(cause.get("step") or "the next step").replace("_", " ")
    owner = _owner(data.get("roles") if isinstance(data.get("roles"), dict) else {})
    software = _known(0, "assumed: no software is built")
    cost = {"one_off": UNKNOWN, "recurring": _known(0, "assumed: nothing new to run"), "development": software,
            "setup": UNKNOWN, "training": UNKNOWN, "time_to_value": UNKNOWN}
    if kind == "internal_wait" and str(cause.get("rule_status") or "").startswith("the policy requires"):
        policy = next((e.get("id") for e in cause.get("evidence") or [] if e.get("system") == "policy"), None)
        chosen, next_step = "question", (f"The policy asks for this wait{f' ({policy})' if policy else ''}. Ask the "
                                         f"{owner} whether the rule is still needed.")
        reasons = {
            "question": "The wait is the policy. Only the person who owns the rule can change it.",
            "delete": "Not before the rule is changed.",
            "simplify": "Nothing to simplify while the rule stands.",
            "accelerate": "A faster hand-over would still follow the rule's timing.",
            "automate": "Automating the hand-over would keep the wait.",
        }
    elif kind == "internal_wait" and cause.get("obsolete_rule_suspected"):
        hour = _batch(cause)
        stop = f"end the {hour} batch" if hour else "stop holding work back"
        chosen, next_step = "delete", f"With the {owner}'s approval, {stop}: {do} as soon as it is ready."
        reasons = {
            "question": f"Ask the {owner} whether anything still requires the delay; the person doing it says it used to.",
            "delete": "If nothing requires it, the delay itself goes. Nothing has to be built.",
            "simplify": "Nothing is left to simplify once the delay is removed.",
            "accelerate": "A faster batch would still be a batch.",
            "automate": "Automating the hand-over would keep a rule that may not be needed.",
        }
    elif kind == "internal_wait":
        chosen, next_step = "simplify", f"Name one person to {do} as soon as it is ready, with that as the only trigger."
        reasons = {
            "question": f"Ask why ready records wait before {step}; the input does not say.",
            "delete": f"{step.capitalize()} itself looks necessary: working records pass through it too.",
            "simplify": "One trigger and one owner remove the waiting without new software.",
            "accelerate": "Faster work does not shorten time spent waiting to start.",
            "automate": "Only if the one trigger is still missed.",
        }
    elif kind == "external_wait":
        chosen, next_step = "question", (f"Ask whether {noun} is really needed before work can start, and give the "
                                         f"outside party a date and one named person who follows it up.")
        cost["recurring"] = UNKNOWN
        reasons = {
            "question": "The wait is outside the team: first find out whether the input is needed at all.",
            "delete": "Cannot be removed without knowing it is not required.",
            "simplify": "A single checklist for the outside party, after the question is answered.",
            "accelerate": "A follow-up date is the only lever the team has.",
            "automate": "Automatic reminders come last; they do not supply the missing input.",
        }
    elif kind == "missing_owner":
        chosen, next_step = "simplify", f"Set a default owner for {step}, with the {owner} as the fallback."
        reasons = {"question": "Ask why the owner was missing.", "delete": "An owner is required.",
                   "simplify": "A default owner removes the gap.", "accelerate": "Not needed with a default owner.",
                   "automate": "Only if the default owner is still missed."}
    elif kind in ("rework", "slow_step"):
        chosen, next_step = "simplify", f"Look at five recent records at {step} and remove the most common extra turn."
        reasons = {"question": f"Ask what {step} must check, and who says so.",
                   "delete": "Remove checks nobody uses.", "simplify": "Fewer turns cost less than faster turns.",
                   "accelerate": "After the extra turns are gone.", "automate": "Only a step that is already simple."}
    else:
        chosen, next_step = "question", f"Record when work on {step} starts and ends, then decide."
        cost["recurring"] = UNKNOWN
        reasons = {rung: "The data do not show the cause, so no change is proposed yet." for rung in RUNGS}
    return {"ladder": _ladder(chosen, reasons), "chosen": chosen, "next_step": next_step, "approval_from": owner,
            "cost": cost}


def verification(cause: dict, money, step: str) -> dict:
    """How to see whether it worked, against what, and when to stop."""
    benchmark = cause.get("benchmark") or {}
    within = benchmark.get("minutes")
    external = cause.get("cause_type") == "external_wait"
    metric = (f"records with {step} there by the agreed date" if external
              else f"share of ready records that wait no longer than {within} minutes before {step}" if within is not None
              else f"share of ready records that do not wait overnight before {step}")
    return {
        "metric": metric,
        "business_metric": "approved and billed units in the period",
        "baseline": {"value": money.billed_now, "basis": "observed" if money.billed_now is not None else "unknown"},
        "period": "two weeks, then one full billing month",
        "control": (f"record {benchmark['record']}, handled in {within} minutes" if benchmark.get("record")
                    else "the month before the change"),
        "usage_indicators": [metric, "spare capacity slots that get used"],
        "stop_rule": "Stop if after two weeks the waiting has not fallen or no additional unit is billed.",
        "establishes_roi": "Additional billed units against the baseline, less the cost of the change, "
                           "with the cash received recorded separately.",
    }
