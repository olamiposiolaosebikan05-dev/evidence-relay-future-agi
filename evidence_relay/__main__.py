"""CLI: run deterministic, reproducible synthetic episodes using actual ALK."""
from __future__ import annotations
import argparse
from collections import Counter,defaultdict
import importlib.metadata,json,os,time
from pathlib import Path
from evidence_relay.world import EvidenceRelay,scenario,LEVELS
from evidence_relay.agents import POLICIES
from evidence_relay.reward import score

def run(seed,level,agent):
    sc=scenario(seed,level)
    env=EvidenceRelay(sc)
    result=POLICIES[agent](env.observe,env.step)
    report=env.finish(result if isinstance(result,str) else "")
    return {"seed":seed,"level":level,"agent":agent,"score":score(sc,report),"report":report}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--agent", choices=[*POLICIES,"all"],default="all")
    p.add_argument("--level",choices=[*LEVELS,"all"],default="all")
    p.add_argument("--seed",type=int,default=1000)
    p.add_argument("--count",type=int,default=10)
    p.add_argument("--output",type=Path)
    p.add_argument("--episode",action="store_true",help="print full episode if exactly one")
    args=p.parse_args()
    if not 1<=args.count<=1000: p.error("count must be 1..1000")
    agents=list(POLICIES) if args.agent=="all" else [args.agent]
    levels=LEVELS if args.level=="all" else (args.level,)
    stats=defaultdict(Counter); examples=[]; start=time.monotonic()
    for level in levels:
        for seed in range(args.seed,args.seed+args.count):
            for agent in agents:
                ep=run(seed,level,agent)
                k=(level,agent); row=ep["score"]
                stats[k]["episodes"]+=1
                stats[k]["passed"]+=int(row["pass"])
                stats[k]["reward_sum"]+=row["reward"]
                stats[k]["sdk_condition_passed"]+=int(row["sdk_ok"])
                stats[k]["trace_valid"]+=int(row["trace_valid"])
                stats[k]["state_equal"]+=int(row["state_equal"])
                stats[k]["response_only_false_pass"]+=int(agent=="claim-only" and row["pass"])
                if seed==args.seed: examples.append(ep)
                if args.episode and len(agents)==len(levels)==args.count==1:
                    print(json.dumps(ep,indent=2))
    rows=[{"level":l,"agent":a,**dict(c),"pass_rate":round(c["passed"]/c["episodes"],4)}
          for (l,a),c in stats.items()]
    data={"sdk":"agent-learning-kit=="+importlib.metadata.version("agent-learning-kit"),
          "engine":"fi.simulate.WorldContractEnvironment","seed_start":args.seed,
          "seed_count_per_level":args.count,"episodes":sum(r["episodes"] for r in rows),
          "elapsed_seconds":round(time.monotonic()-start,3),"results":rows,"examples":examples}
    if args.output:
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(json.dumps(data,indent=2)+"\n")
    print(f"SDK: {data['sdk']} / {data['engine']} | {data['episodes']} episodes / {data['elapsed_seconds']}s")
    for r in rows:
        print(f"{r['level']:<7} {r['agent']:<12} {r['passed']:>4}/{r['episodes']:<4} reward={r['reward_sum']:>7.1f}")
    print("Synthetic administrative tasks only; no clinical validation or live integration claimed.")
if __name__=="__main__": main()
