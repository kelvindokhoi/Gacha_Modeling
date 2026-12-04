import unittest
from unittest.mock import patch

import simulations
from gacha_sim import AE_params, HSR_params, GachaSystem


class BudgetAccountingTests(unittest.TestCase):
    def test_urgent_comparison_counts_events_in_order(self):
        model = next(model for model in simulations.MODELS if model["name"] == "Endfield")
        for case, expected in (("urgent", (80, 31)), ("none", (80, 100)), ("regular", (30, 30))):
            engine = GachaSystem(AE_params)
            def outcome(rate):
                if case == "urgent":
                    return engine.pull_number == 30 and engine.extra_pull_count == 1
                if case == "regular":
                    return engine.pull_number == 30 and engine.extra_pull_count == 0
                return False
            with patch.object(simulations, "make_engine", return_value=engine), patch.object(engine, "pull_helper", side_effect=outcome):
                self.assertEqual(simulations.urgent_comparison_trial(model), expected)

    def test_caps_across_milestones_and_two_patches(self):
        for params in (HSR_params, AE_params):
            for accounting in ("A", "B"):
                for budget in range(1, 261):
                    engine = GachaSystem(params)
                    saved = 0
                    for banner in range(2):
                        if banner:
                            engine.new_season()
                        result = simulations.play_patch(engine, budget, accounting, saved)
                        saved = result["paid_pulls_left"]
                        with self.subTest(accounting=accounting, budget=budget, banner=banner):
                            if accounting == "A":
                                self.assertEqual(result["attempts"], budget)
                            else:
                                self.assertEqual(result["regular_pulls"], budget)
                                self.assertEqual(saved, 0)
                            self.assertEqual(result["attempts"], result["regular_pulls"] + result["urgent_pulls"])

    def test_excess_bonus_wins_never_enter_results(self):
        for accounting, expected_urgent in (("A", 1), ("B", 10)):
            engine = GachaSystem(AE_params)
            # Regular pulls fail; every executed urgent pull wins a featured copy.
            def outcome(rate):
                return engine.extra_pull_count > 0

            with patch.object(engine, "pull_helper", side_effect=outcome):
                result = simulations.play_patch(engine, 31, accounting, 0)
            self.assertEqual(result["urgent_pulls"], expected_urgent)
            self.assertEqual(len(engine.extra_history), expected_urgent)
            regular_wins = sum(win for _, win in engine.history)
            self.assertEqual(result["copies"], expected_urgent + regular_wins)
            if accounting == "A":
                self.assertEqual(result["copies"], 1)
                self.assertEqual(result["attempts"], 31)
                self.assertEqual(result["first_copy_pull"], 30)


if __name__ == "__main__":
    unittest.main()
