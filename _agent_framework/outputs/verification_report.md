# Verification report

## Summary

| Check | Result |
|---|---|
| Cited numbers from `results/*.csv`, checked by `skills/verify-facts/check_numbers.py` | 239 MATCH, 0 MISMATCH, 0 UNSOURCED |
| Validation rows with text cells (1, 4, 20), checked by hand against `results/05_validation_checks.csv` | 3 MATCH |
| Every `tasks.txt` requirement for Tasks 2, 3, 4 has its own heading, in order | yes |
| Reflection items (process, why, changes, easy, challenges, conclusions) are facts only, marked for the group | yes: Task 2 has 5 markers, Task 3 has 3, Task 4 has 5 |
| Report prose written for the group | none found |
| Full run reproduces the committed results | every CSV identical to `cdd08c9` except the renamed column `placeholder_budget` → `income_budget` |
| Validation checks in the full run | 36 of 36 pass |

## Hand-checked rows

| Row | Outline says | CSV says | Status |
|---|---|---|---|
| 1, no-pity geometric check | expected 0.6358, simulated 0.6361 (95% 0.6314–0.6408) | same | MATCH |
| 4, HSR first soft-pity boost | none / none | none / none | MATCH |
| 20, HSR 56.25% first soft-pity boost | none / none | none / none | MATCH |

## Claims from the sub-agents, checked by the lead

| Claim | Checked against | Status |
|---|---|---|
| Endfield income 21/31 per patch is the original Arknights' numbers; Endfield is ~17 (F2P) / ~31 (monthly card) per 30 days | the playerauctions page itself | CONFIRMED |
| HSR 100/125 covers all of Version 4.6, 28 Sep–10 Nov 2026 (44 days), assuming maximum participation | the uu-top page itself | CONFIRMED |
| Under accounting A, saved paid pulls are never spent in patch 2 | `simulations.py`, `play_patch`: `attempt_limit = new_paid_pulls` under A | CONFIRMED (design question for the group) |
| `test_budget_accounting.py` exists and passes | file is in the repo (Nguyen's); 3 tests | CONFIRMED by the Task 2 agent |
| Endfield `soft_pity_step` 0.05 has no source | ADR-001 cites the Endfield Talos Wiki for +5% per pull | PARTLY WRONG: the source is in ADR-001, just not in the code |
