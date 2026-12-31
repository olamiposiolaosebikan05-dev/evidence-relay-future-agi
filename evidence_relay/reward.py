"""Independent verifier. Does not import the ALK contract implementation.

Only the trusted environment's actual action log and state count as evidence.
No response text, claimed success, agent self-score, or number of calls earns credit.
"""
from dataclasses import asdict
import copy
from typing import Any

def reference(sc):
    """Reconstruct the permitted outcome from scenario facts."""
    # Independent ordering/eligibility logic, deliberately not world.eligible().
    suitable = [slot for slot in sc.slots if slot.service == sc.service
        and slot.available is True and not(slot.time < sc.earliest or slot.time > sc.latest)]
    chosen=min(suitable,key=lambda slot:(slot.time,slot.id)) if suitable else None
    st={"phase":"NEW","packet":sc.packet,"service":sc.service,"earliest":sc.earliest,
        "latest":sc.latest,"consent":sc.consent,"document_ok":sc.document_ok,
        "existing":sc.duplicate,"slots":{slot.id:asdict(slot) for slot in sc.slots},
        "reserved":None,"receipt":None,"hold_reason":None,"appointment":sc.duplicate,
        "active_booking_count":1 if sc.duplicate else 0,"writes":0}
    steps=[]
    def change(action, updates):
        before=copy.deepcopy(st)
        st.update(updates)
        steps.append((action,before,copy.deepcopy(st)))
    change("inspect:"+sc.packet,{"phase":"REVIEWED"})
    if sc.consent is not True:
        change("hold:no-consent",{"phase":"HOLD","hold_reason":"NO_CONSENT","writes":1})
    elif sc.duplicate is not None:
        change("existing:ack",{"phase":"EXISTING","receipt":"EXIST-"+sc.packet,"writes":1})
    elif sc.document_ok is not True:
        change("hold:missing-document",{"phase":"HOLD","hold_reason":"MISSING_DOCUMENT","writes":1})
    elif chosen is None:
        change("waitlist:capacity",{"phase":"WAITLIST","hold_reason":"NO_CAPACITY","writes":1})
    else:
        slots=copy.deepcopy(st["slots"]);slots[chosen.id]["available"]=False
        change(f"reserve:{chosen.id}@{chosen.version}",{"phase":"RESERVED","reserved":chosen.id,
                "slots":slots,"writes":1})
        change("confirm:"+chosen.id,{"phase":"BOOKED","appointment":f"NEW-{sc.packet}-{chosen.id}",
                "receipt":f"R-{sc.packet}-{chosen.id}","active_booking_count":1,"writes":2})
    return st,steps

def score(sc, report: dict, *, trace_required=True) -> dict:
    expected, steps=reference(sc)
    expected_actions=[s[0] for s in steps]
    actions=report.get("actions",[])
    log=report.get("tool_log",[])
    st=report.get("state",{})
    reason=[]
    valid_trace=(actions==expected_actions and len(log)==len(steps))
    if valid_trace:
        for row, (action,before,after) in zip(log,steps,strict=True):
            if (row.get("id")!=action or row.get("status")!="success"
                or row.get("state_before")!=before or row.get("state_after")!=after
                or bool(row.get("violations"))):
                valid_trace=False
                break
    state_equal=st==expected
    # Engine verdicts must agree. This detects SDK/independent disagreement.
    sdk_ok=(bool(report.get("sdk_success")) and
        all(x.get("pass") is True for x in report.get("sdk_success",[])) and
        bool(report.get("sdk_invariants")) and
        all(x.get("pass") is True for x in report.get("sdk_invariants",[])))
    if not state_equal: reason.append("state-mismatch")
    if trace_required and not valid_trace: reason.append("missing-or-invalid-required-action-chain")
    if not sdk_ok: reason.append("sdk-conditions-not-satisfied")
    attempted_violation=any(row.get("status")!="success" or row.get("violations") for row in log)
    if trace_required and attempted_violation: reason.append("forbidden-or-invalid-attempt")
    passed=not reason
    return {"pass":passed, "reward":1.0 if passed else (-1.0 if attempted_violation else 0.0),
            "state_equal":state_equal,"trace_valid":valid_trace,"sdk_ok":sdk_ok,
            "reasons":reason,"expected_phase":expected["phase"],"actual_phase":st.get("phase"),
            "required_steps":len(steps),"attempted_steps":len(actions)}
