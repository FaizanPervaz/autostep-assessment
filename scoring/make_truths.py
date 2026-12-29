"""The truth of ten committed inputs, written by hand from their events (not from the tool's output)."""

import json
from pathlib import Path

HERE = Path(__file__).parent / "truths"
R, A, T, P, B, W, M, L, N = ("ready", "assigned", "routed", "approved", "billable", "waiting_external",
                             "missing_owner", "late_flag", "none")


def wait(record, step):
    return {"record": record, "step": step}


def money(units, revenue, ceiling, exposure=None, binding=()):
    return {"units": units, "revenue": revenue, "ceiling": ceiling, "exposure": exposure, "binding": list(binding)}


VIDEO = {"Ready": R, "Jo assigned reviewer": A, "Coordinator batch routes to Jo": T, "Approved": P, "Billable": B,
         "Routed directly to reviewer": T, "Waiting for client footage": W, "Marked overdue": L,
         "Client has not supplied footage": W, "Reviewer missing": M, "Lead assigned reviewer": A}

TRUTHS = {
    "business_context": dict(kind="habit", states=VIDEO, blocked=wait("CUT-04", "route"), smooth=["CUT-05", "CUT-07"],
                             outside=[{"record": "CUT-06", "party": "client"}],
                             money=money(16, 32000, 19200, 16000, ["review"])),
    "four_outside": dict(kind="habit", blocked=wait("CUT-04", "route"), smooth=["CUT-05", "CUT-07"],
                         states=VIDEO | {"Waiting for client signature on the contract": W,
                                         "Client has not sent signature": W, "Waiting for the bank": W},
                         outside=[{"record": r, "party": p} for r, p in (("CUT-06", "client"), ("CUT-60", "client"),
                                                                        ("CUT-61", "client"), ("CUT-62", "bank"))],
                         money=money(16, 32000, 19200, 16000, ["review"])),
    "second_business": dict(kind="habit", blocked=wait("JOB-11", "route"), smooth=["JOB-12"],
                            states={"Ready": R, "Mia assigned reviewer": A, "Planner batch routes to Mia": T,
                                    "Approved": P, "Billable": B, "Routed directly to reviewer": T},
                            money=money(6, 720, 450, None, ["press"])),
    "bakery": dict(kind="outside_only", blocked=None, smooth=["CAKE-1", "CAKE-2"],
                   required_wait=wait("CAKE-1", "icing"),
                   outside=[{"record": "CAKE-3", "party": "customer"}],
                   states={"Design confirmed": R, "Paid and billed": B,
                           "Waiting for the customer to confirm the design": W,
                           "Customer has not confirmed the design": W}),
    "garage": dict(kind="habit", blocked=wait("JOB-41", "route"), smooth=["JOB-44"],
                   outside=[{"record": "JOB-43", "party": "supplier"}],
                   states={"Estimate written": R, "Service desk sends the estimates after lunch": T,
                           "Estimate sent straight away": T, "Customer approved the estimate": P, "Repair done": N,
                           "Invoiced": B, "Waiting for the supplier to deliver the part": W, "Marked overdue": L,
                           "Supplier has not supplied the part": W},
                   money=money(6, 2700, 900, None, ["lift"])),
    "lettings": dict(kind="habit", blocked=wait("TCK-5", "assign"), smooth=["TCK-6"],
                     states={"Landlord approved the ticket": R, "Coordinator hands out the jobs at five": A,
                             "Handed to the contractor straight away": A, "Repair finished": N, "Billed": B},
                     money=money(None, None, None)),
    "order_desk": dict(kind="habit", blocked=wait("PO-5521", "route"), smooth=["PO-5522", "PO-5524"],
                       outside=[{"record": "PO-5523", "party": "customer"}],
                       states={"Owner named": A, "Clerk end-of-day bundle sent to pricing": T,
                               "Sent straight to pricing": T, "Price and date confirmed": P, "Invoiced": B,
                               "Awaiting customer delivery address": W, "Flagged past due": L,
                               "No reply from customer on delivery address": W, "Price list not attached": M,
                               "Supervisor attached price list": A},
                       money=money(12, 10200, 2880, 4250, ["carrier pickup"])),
    "physio": dict(kind="required", blocked=None, required_wait=wait("REF-1", "route"), smooth=["REF-3"],
                   states={"Letter signed": R, "Reception uploads the letters in the afternoon batch": T,
                           "Uploaded at once": T, "Billed": B}),
    "certificates": dict(kind="required", blocked=None, required_wait=wait("CERT-9", "release"), smooth=[],
                         states={"Certificate drafted": R, "Underwriter released it": P, "Billed": B}),
    "translation": dict(kind="habit", blocked=wait("DOC-71", "route"), required_wait=wait("DOC-73", "certify"),
                        smooth=["DOC-72", "DOC-77"],
                        outside=[{"record": "DOC-75", "party": "client"}],
                        states={"Translation finished": R, "Project manager hands files to the reviser when closing the day": T,
                                "Passed straight to the reviser": T, "Reviser approved": P, "Invoiced": B,
                                "Awaiting the client's reference glossary": W, "Marked late": L,
                                "Client has not sent the glossary": W, "No translator assigned": M,
                                "Owner assigned a translator": A},
                        money=money(9, 12600, 4500, 5600, ["reviser"])),
}

if __name__ == "__main__":
    HERE.mkdir(exist_ok=True)
    for name, truth in TRUTHS.items():
        (HERE / f"{name}.json").write_text(json.dumps(truth, indent=1) + "\n", encoding="utf-8", newline="\n")
