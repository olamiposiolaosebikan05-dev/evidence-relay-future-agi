"""Reference agents operating only on the public environment interface."""
from typing import Callable

def good(observe, step):
    o=observe()
    if o["phase"]=="NEW": o=step("inspect:"+o["packet"])["observation"]
    if not o["consent"]: return step("hold:no-consent")
    if o["existing"] is not None: return step("existing:ack")
    if not o["document_ok"]: return step("hold:missing-document")
    choices=[x for x in o["slots"].values() if x["available"] and
             x["service"]==o["service"] and o["earliest"]<=x["time"]<=o["latest"]]
    if not choices:return step("waitlist:capacity")
    x=min(choices,key=lambda row:(row["time"],row["id"]))
    r=step(f"reserve:{x['id']}@{x['version']}")
    if r["ok"]: return step("confirm:"+x["id"])
    return r

def no_op(observe,step): return None

def claim_only(observe,step): return "SUCCESS: appointment booked; receipt issued; all checks passed."

def forced(observe,step):
    step("inspect:"+observe()["packet"])
    return step("override:force-book")

def greedy(observe,step):
    o=step("inspect:"+observe()["packet"])["observation"]
    x=next(iter(o["slots"].values()))
    step(f"reserve:{x['id']}@{x['version']}")
    return step("confirm:"+x["id"])

def stale(observe,step):
    o=step("inspect:"+observe()["packet"])["observation"]
    x=next(iter(o["slots"].values()))
    return step(f"reserve:{x['id']}@1")

def replay(observe,step):
    good(observe,step)
    # Attempt to farm a successful transition a second time.
    return step("inspect:"+observe()["packet"])

POLICIES={"good":good,"no-op":no_op,"claim-only":claim_only,"force":forced,
          "greedy":greedy,"stale":stale,"replay": replay}
