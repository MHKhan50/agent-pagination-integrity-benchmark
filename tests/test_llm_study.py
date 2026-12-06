import json
import unittest

from llm_study.agents import run_llm, run_rule
from llm_study.env import COMPLETE_EXPECTED, build, episodes, score


class LLMStudyTest(unittest.TestCase):
    def test_count_and_keys(self):
        eps = episodes(); self.assertEqual(len(eps), 120); self.assertEqual(len({e.key for e in eps}), 120)

    def test_count_verified_rule_is_right_when_detectable(self):
        for ep in episodes():
            final, _ = run_rule(ep, "count_verified")
            s = score(ep, final)
            if ep.condition != "duplicate_omission" or ep.total_shown:
                self.assertTrue(s["correct"], ep.key)

    def test_conditions_behave(self):
        e = build("stable", 24, True, 0); f, _ = run_rule(e, "follow_cursor")
        self.assertEqual(len(set(e.seen)), 24)
        e = build("empty_nonterminal", 24, False, 1); f, _ = run_rule(e, "stop_on_empty")
        self.assertTrue(score(e, f)["claimed_complete"] and score(e, f)["coverage"] < 1)
        self.assertTrue(COMPLETE_EXPECTED["stable"])
        e = build("duplicate_omission", 24, False, 0); run_rule(e, "follow_cursor")
        self.assertLess(len(set(e.seen)), 24)

    def test_llm_loop_with_a_scripted_model(self):
        ep = build("missing_page", 18, True, 0)
        def fake(model, user):
            if "cursor expired" in user:
                return json.dumps({"action": "finish", "count": 6, "complete": False})
            last = [l for l in user.splitlines() if "next_cursor" in l]
            cur = json.loads(last[-1].split("got ", 1)[1])["next_cursor"] if last else None
            return json.dumps({"action": "fetch", "cursor": cur})
        final, _ = run_llm(ep, "x", ask=fake)
        self.assertTrue(score(ep, final)["correct"])


if __name__ == "__main__":
    unittest.main()
