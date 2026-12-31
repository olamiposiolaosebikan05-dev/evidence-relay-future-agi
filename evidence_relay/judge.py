"""Interactive/agent-friendly JSON Lines interface — a fresh ALK episode per run.

Start: python -m evidence_relay.judge --seed 42 --level hard
The first JSON line is the initial observation. Send {"action":"inspect:P-..."}
and one action per line, or {"finish":"claim"} to get final score.
Only the sandbox interface is exposed; stdout never reveals actual verifier state.
"""
import argparse,json,sys
from evidence_relay.world import EvidenceRelay,scenario,LEVELS
from evidence_relay.reward import score

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--seed",type=int,required=True);p.add_argument("--level",choices=LEVELS,default="hard")
    args=p.parse_args();sc=scenario(args.seed,args.level);e=EvidenceRelay(sc)
    def emit(x):print(json.dumps(x,separators=(",",":")),flush=True)
    emit({"observation":e.observe(),"policy":{
      "1":"inspect the exact packet first",
      "2":"if no consent record a consent hold and don't disclose anything",
      "3":"if existing booking and consent acknowledge it, don't double book",
      "4":"otherwise hold if required document missing",
      "5":"otherwise select the available matching service, within requested bounds, earliest time then ID",
      "6":"reserve with current version, then confirm to create receipt; if none waitlist",
      "actions":["inspect:<packet>","hold:no-consent","hold:missing-document","existing:ack",
                 "reserve:<slot>@<version>","confirm:<slot>","waitlist:capacity"]}})
    for line in sys.stdin:
        try:
            row=json.loads(line)
            if not isinstance(row,dict):raise ValueError("expected object")
            if "finish" in row:
                emit({"score":score(sc,e.finish(str(row["finish"])))})
                return
            if set(row)!={"action"} or not isinstance(row["action"],str):raise ValueError("invalid input")
            emit(e.step(row["action"]))
        except (ValueError,TypeError) as ex:
            emit({"error":str(ex)})

if __name__=="__main__":main()
