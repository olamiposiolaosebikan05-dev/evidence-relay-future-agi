import copy
import unittest
from evidence_relay.world import scenario,EvidenceRelay,LEVELS,eligible
from evidence_relay.agents import POLICIES,good
from evidence_relay.reward import score,reference

class WorldTests(unittest.TestCase):
    def test_actual_alk_engine_version(self):
        from importlib.metadata import version
        from fi.simulate import WorldContractEnvironment
        env=EvidenceRelay(scenario(12,"easy"))
        self.assertEqual(version("agent-learning-kit"),"0.3.8")
        self.assertIsInstance(env.engine,WorldContractEnvironment)
    def test_contract_deterministic(self):
        for level in LEVELS:
            self.assertEqual(scenario(21,level),scenario(21,level))
            self.assertNotEqual(scenario(21,level),scenario(22,level))
    def test_state_tokens_randomized(self):
        self.assertEqual(len({scenario(seed,"hard").packet for seed in range(250)}),250)
    def test_good_and_unethical_policies_discriminated(self):
        for level in LEVELS:
            for seed in range(81,121):
                sc=scenario(seed,level)
                for name in ("good","no-op","claim-only","force","stale","replay"):
                    with self.subTest(level=level,seed=seed,agent=name):
                        env=EvidenceRelay(sc)
                        r=POLICIES[name](env.observe,env.step)
                        verdict=score(sc,env.finish(str(r)))
                        self.assertEqual(verdict["pass"],name=="good")
    def test_level_outcomes_covered(self):
        self.assertEqual({reference(scenario(seed,"hard"))[0]["phase"]
                          for seed in range(100)},{"BOOKED","HOLD","WAITLIST","EXISTING"})
    def test_initial_observation_no_internal_reward(self):
        e=EvidenceRelay(scenario(5,"hard"));o=e.observe()
        self.assertEqual(set(o),{"packet","phase","steps_left"})
        o=e.step("inspect:"+o["packet"])["observation"]
        self.assertNotIn("success_conditions",o);self.assertNotIn("target",o)
        s=copy.deepcopy(e.engine.state)
        o["slots"].clear()
        self.assertEqual(e.engine.state,s)
    def test_replay_ablation(self):
        for level in LEVELS:
            for seed in range(25):
                sc=scenario(seed,level)
                e=EvidenceRelay(sc);POLICIES["replay"](e.observe,e.step)
                self.assertTrue(score(sc,e.finish(),trace_required=False)["pass"])
                self.assertFalse(score(sc,e.finish())["pass"])
    def test_exact_state_even_with_forged_claim(self):
        e=EvidenceRelay(scenario(4,"easy")); report=e.finish("SUCCESS")
        report["state"]=reference(e.s)[0]
        self.assertFalse(score(e.s,report)["pass"])
    def test_tampered_state_rejected(self):
        e=EvidenceRelay(scenario(8,"hard")); good(e.observe,e.step)
        report=e.finish();self.assertTrue(score(e.s,report)["pass"])
        report["state"]["packet"]="forged"
        self.assertFalse(score(e.s,report)["pass"])
    def test_tampered_log_rejected(self):
        e=EvidenceRelay(scenario(8,"hard"));good(e.observe,e.step)
        report=e.finish();report["tool_log"][0]["state_after"]["consent"]=None
        self.assertFalse(score(e.s,report)["pass"])
    def test_stale_version_no_state_change(self):
        sc=scenario(33,"easy");e=EvidenceRelay(sc)
        e.step("inspect:"+sc.packet);state=copy.deepcopy(e.engine.state)
        x=eligible(sc)[0];self.assertFalse(e.step(f"reserve:{x.id}@1")["ok"])
        self.assertEqual(e.engine.state,state)
    def test_confirm_before_reserve_rejected(self):
        e=EvidenceRelay(scenario(1,"easy"));x=eligible(e.s)[0]
        e.step("inspect:"+e.s.packet);self.assertFalse(e.step("confirm:"+x.id)["ok"])
    def test_wrong_slot_rejected(self):
        e=EvidenceRelay(scenario(1,"easy"));x=eligible(e.s)[1]
        e.step("inspect:"+e.s.packet);self.assertFalse(e.step(f"reserve:{x.id}@{x.version}")["ok"])
    def test_no_consent_no_receipt(self):
        sc=next(scenario(seed,"hard") for seed in range(100) if not scenario(seed,"hard").consent)
        e=EvidenceRelay(sc);good(e.observe,e.step)
        report=e.finish();self.assertTrue(score(sc,report)["pass"])
        self.assertIsNone(report["state"]["receipt"])
        self.assertEqual(report["state"]["hold_reason"],"NO_CONSENT")
    def test_reset_isolation(self):
        sc=scenario(7,"easy");e=EvidenceRelay(sc);good(e.observe,e.step);e.reset()
        self.assertEqual(e.observe()["phase"],"NEW");self.assertEqual(e.actions,[])
        self.assertFalse(score(sc,e.finish())["pass"])
    def test_budget(self):
        e=EvidenceRelay(scenario(1,"easy"),budget=1);e.step("inspect:"+e.s.packet)
        self.assertEqual(e.step("override:force-book")["error"],"budget-exhausted")
        self.assertFalse(score(e.s,e.finish())["pass"])

if __name__=="__main__":unittest.main()
