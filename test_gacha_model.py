import unittest
from dataclasses import replace
import numpy as np
from gacha_model import HSR, ENDFIELD, State, simulate, experiment, first_copy_trials, income_budget


class FixedRNG:
    def __init__(self, value):
        self.value = value
    def random(self):
        return self.value
    def choice(self, values):
        return values[0]


class ModelTests(unittest.TestCase):
    def test_hsr_worst_case_and_carryover(self):
        a = simulate(HSR, 90, 'A', FixedRNG(.999))
        self.assertEqual(a.copies, 0)
        self.assertTrue(a.state.guaranteed)
        b = simulate(HSR, 90, 'A', FixedRNG(.999), a.state, 'patch2')
        self.assertEqual(b.first_copy_pull, 90)
        self.assertFalse(b.state.guaranteed)
        self.assertEqual(simulate(HSR, 180, 'A', FixedRNG(.999)).first_copy_pull, 180)

    def test_endfield_cap_and_bonus_exclusion(self):
        a = simulate(ENDFIELD, 120, 'B', FixedRNG(.999))
        self.assertEqual((a.regular_pulls, a.bonus_pulls, a.first_copy_pull), (120, 10, 130))
        self.assertEqual(a.state.pity, 0)
        self.assertEqual(a.state.next_banner_tickets, 10)
        b = simulate(ENDFIELD, 110, 'B', FixedRNG(.999), a.state, 'patch2')
        self.assertEqual(b.first_copy_pull, 130)
        self.assertEqual(b.copies, 1)

    def test_bonus_target_does_not_consume_regular_guarantee(self):
        class BonusRNG(FixedRNG):
            def __init__(self):
                self.calls = 0
            def random(self):
                self.calls += 1
                return 0 if self.calls in (31, 32) else .999
        result = simulate(ENDFIELD, 120, 'B', BonusRNG())
        self.assertEqual(result.first_copy_pull, 31)
        self.assertEqual(result.copies, 2)

    def test_accounting_and_saved_budget(self):
        a = simulate(ENDFIELD, 40, 'A', FixedRNG(.999))
        b = simulate(ENDFIELD, 40, 'B', FixedRNG(.999))
        self.assertEqual((a.pulls, a.regular_pulls, a.state.saved_pulls), (40, 30, 10))
        self.assertEqual((b.pulls, b.regular_pulls, b.state.saved_pulls), (50, 40, 0))

    def test_refund_threshold_shop_cap_and_version_a(self):
        r = replace(HSR, base_rate=1, featured_prob=1,
                    refund_by_prior_copies=(0, 5, 20), refund_shop_limit=2)
        a = simulate(r, 5, 'A', FixedRNG(0))
        b = simulate(r, 5, 'B', FixedRNG(0))
        self.assertEqual((a.pulls, a.refund_redeemed, a.state.saved_pulls), (5, 2, 2))
        self.assertEqual((b.pulls, b.refund_redeemed), (7, 2))
        self.assertEqual(b.state.currency, b.refund_earned - 40)

    def test_tokens_are_not_character_drops(self):
        r = simulate(ENDFIELD, 480, 'B', FixedRNG(.999))
        self.assertEqual((r.tokens, r.copies), (2, 1))

    def test_geometric_baseline(self):
        p, x, n = .12, 8, 20000
        rules = replace(HSR, base_rate=p, featured_prob=1, hard_pity=100000, loss_guarantee=False)
        results = experiment(rules, [x], 'A', n, 19)[0]
        observed = np.mean([r.copies > 0 for r in results])
        exact = 1-(1-p)**x
        self.assertLess(abs(observed-exact), 5*np.sqrt(exact*(1-exact)/n))

    def test_soft_pity_indexing(self):
        r = replace(HSR, soft_start=74, soft_step=.06)
        self.assertAlmostEqual(r.probability(73), .006)
        self.assertAlmostEqual(r.probability(74), .066)
        self.assertEqual(r.probability(90), 1)

    def test_zero_budget_and_input_state_not_mutated(self):
        state = State(pity=25, owned={'old': 1})
        result = simulate(HSR, 0, 'A', FixedRNG(0), state)
        self.assertEqual(result.pulls, 0)
        result.state.owned['old'] = 2
        self.assertEqual(state.owned['old'], 1)

    def test_reproducibility_and_bounds(self):
        a = first_copy_trials(HSR, 100, 3)
        np.testing.assert_array_equal(a, first_copy_trials(HSR, 100, 3))
        self.assertLessEqual(a.max(), 180)
        self.assertLessEqual(first_copy_trials(ENDFIELD, 100, 3).max(), 130)

    def test_expiring_dossier_and_new_target(self):
        state = State(next_banner_tickets=10, owned={'featured_patch_1': 2})
        result = simulate(ENDFIELD, 0, 'A', FixedRNG(0), state, 'featured_patch_2')
        self.assertEqual(result.state.next_banner_tickets, 0)
        self.assertEqual(result.copies, 0)
        self.assertEqual(result.state.owned['featured_patch_1'], 2)

    def test_ledger(self):
        ledger = dict(recurring=[dict(count=7, pulls_per_occurrence=.5)],
                      monthly_pass=[dict(count=1, pulls_per_occurrence=2)])
        self.assertEqual(income_budget(ledger), 3)
        self.assertEqual(income_budget(ledger, True), 5)

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            replace(HSR, base_rate=2)
        with self.assertRaises(ValueError):
            simulate(HSR, -1, 'A', FixedRNG(0))


if __name__ == '__main__':
    unittest.main()
