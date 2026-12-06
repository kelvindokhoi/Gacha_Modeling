# Task 3: Simulations, facts and outline

Facts and outline only; the group writes all prose. Numbers come from `results/` (run of 4 Dec 2026, code at `821f4ec` plus the income-budget relabel), `gacha_sim.py`, `simulations.py`, `monte_carlo_sim.py`, the ADRs and the data READMEs.

Citation note: `(source: results/<file>.csv, key / key / ..., column)` is machine-checked by `_agent_framework/skills/verify-facts/check_numbers.py`. For the baseline models (`HSR`, `Endfield`) the game column repeats the model name, so a row needs one extra cell value to be unique; the last key in those citations is that extra cell (e.g. the 95% lower bound or the mean), not a separate category.

Model names used throughout (simulations.py, MODELS):

| Model | What it changes from the game's baseline | First boosted pull |
|---|---|---|
| HSR | baseline: no soft pity, 0.6% until hard pity 90 | none |
| HSR first boost 74 / 75 / 76 | community soft-pity hypothesis: +6 percentage points per pull from pull 74 / 75 / 76 (`soft_pity_start` 72 / 73 / 74) | 74 / 75 / 76 |
| HSR 56.25% featured | `failsafe5050=True`: a lost 50/50 is re-rolled with chance 1/(1+7) | none |
| Endfield | baseline: `soft_pity_start` 65, +5 points per pull | 67 |
| Endfield first boost 66 | `soft_pity_start` 64 | 66 |
| Endfield 55.6% featured | `failsafe5050=True`, re-roll chance 1/(1+8) | 67 |

## 1. Introductory paragraph: the simulations performed and why
What this part has to show: a list of every simulation, and the reason each one was chosen (task text; rubric "Description of mathematical approach").

Research question these simulations answer (proposal, `Monte Carlo Modeling of Gacha Systems.txt`, 1.1): "How do the different systems affect the distribution of pulls needed, the chance of obtaining a featured character, and the expected number of dupes?"

Planned in the proposal (1.2, 1.3, 2.1, 2.2): first-copy distribution (mean, median, upper percentiles); P(at least one copy) for budget x; copy distribution and expected duplicates; equal-pull, casual F2P and F2P + monthly-pass budgets; accounting versions A and B; two-patch carryover; community hidden soft-pity curves; comparison with public player records. Scope changes since: CZN and duplicate refunds dropped (ADR-003).

| # | Simulation | Which part of the question / proposal it answers | Output |
|---|---|---|---|
| (a) | Per-pull top-rarity chance curve of every model vs the observed per-pull rate (hazard) from tracker data | Checks the rate assumptions every other run depends on; shows where the observed rate jumps (soft pity) | `01_pull_chance.csv/.png` |
| (b) | Pulls until the first featured copy, no budget limit, all 8 models | "distribution of pulls needed": mean, median, p75/p90/p95, worst case, share within 80/90/120/160 pulls | `02_first_copy_unlimited.csv/.png`, `03_first_copy_distribution.csv` |
| (c) | Budget experiments: equal pulls 40-240 per patch and income budgets (HSR F2P 100, Monthly Pass 125; Endfield F2P 21, Monthly Pass 31) x accounting A/B x 2 patches with carryover | "chance of obtaining a featured character" and "expected number of dupes" for a fixed budget; equal pulls compares the systems on the same footing, income budgets compare what a real player gets; A/B is the proposal's accounting question; patch 2 is the proposal's carryover question | `04_budget_results.csv/.png` |
| (d) | Observed pity comparison: simulated pity at a top-rarity drop vs tracker histograms, KS and Wasserstein distances | Proposal's "compare the in-game models with the undisclosed pity models using public player records"; chooses which soft-pity variant is closest (ADR-001 left this open because sources disagree) | `06_pity_comparison.csv/.png` |
| (e) | Endfield urgent-pull counting comparison (exploratory): first top-rarity wait with urgent pulls excluded vs included immediately | The tracker's counting convention is unknown (ADR-003 "Still open"); tests how much the convention moves the fit | `07_urgent_pull_comparison.csv/.png`, `07_urgent_pull_distributions.csv` |
| (f) | Validation runs: geometric no-pity case, hard-pity ceilings, exact average pity, first boosted pull, slowest first copy, accounting caps | Proposal completion criterion "Verified Simulation Modules"; shows the engine does what the equations say before results are trusted | `05_validation_checks.csv` |

Justification facts to draw on **[Group decides wording]**:
- Two variant families are needed because the soft-pity location is not published: HoYoverse publishes no HSR soft-pity curve; for Endfield the Talos Wiki says 66 and Game8 points to 65 (ADR-001, "Kept as is", bug 6).
- The 56.25% / 55.6% failsafe is a community rumour about HSR, also tested on Endfield (ADR-001, bug 14; memory.md).
- For HSR, A and B are identical (no free pulls); for Endfield the A/B difference is whether the 20 urgent pulls at regular pulls 30 and 60 count against the budget (ADR-003, "What accounting A and B mean now").
- Two patches, because the proposal asks what carries into a second patch: pity, the HSR 50/50 guarantee and tokens carry; Endfield's 120 guarantee and milestones reset per banner (ADR-001, `new_season`).
- Observed data available: HSR 16,777,012 five-star results at pity 1-90 from 146 completed character banners (Star Rail Station, snapshot 4 Dec 2026); Endfield 30,119 six-star observations at pity 1-80 (TrackMyPulls, snapshot 4 Dec 2026) (README.md, data READMEs).

## 2. Initial conditions and parameter values ("I should be able to recreate your results")
What this part has to show: everything needed to rerun each simulation and get the same numbers (task text; rubric "Model implementation", "Use of technology").

### 2.1 How to rerun
- Command, from the project root: `python simulations.py` (optional flags `--trials`, `--seed`, `--output`; defaults 10,000, 7899, `results/`) (simulations.py, `main`).
- Needs Python with numpy and matplotlib; the recorded run used CPython 3.13.12 with numpy 2.5.5 and matplotlib 3.11.2 in `_agent_framework/.venv` (pyvenv.cfg; `_agent_framework/log.md`).
- Runtime about 40 minutes for the full run (`_agent_framework/agents/lead.md`).
- Reproduced: the 4 Dec 2026 rerun gave every results CSV identical to the committed results (commit `cdd08c9`); `git diff HEAD -- results` shows only the renamed `placeholder_budget` -> `income_budget` header in `04_budget_results.csv` and the added income-budget lines in `00_headline_numbers.txt` (`_agent_framework/todo.md`; git diff).
- Order of runs in `main`: (a) chance curves, (b) unlimited first copy, (d) pity comparison, (e) urgent comparison, (c) budgets, (f) validation, headline file.

### 2.2 Trials and random seeds
| Item | Value | Source |
|---|---|---|
| Trials per configuration (b, c) | 10,000 | gacha_sim.py `NUM_TRIALS` |
| Simulated drops per model, pity comparison (d) and urgent comparison (e) | 100,000 | simulations.py `PITY_TRIALS` |
| Geometric validation case | rate 0.02, 50 pulls, 40,000 trials | simulations.py `GEOMETRIC_*` |
| Master seed | 7899 = 6767 + sum of the character codes of "HUSS! HUSS! HUSS!" | gacha_sim.py `SEED` |
| Per-scenario seed | `seed_from_labels(7899, labels...)` = first 16 hex digits of SHA-256 of the labels joined by "|", as an integer | monte_carlo_sim.py |
| Seeding | `run_trials` calls `random.seed(seed)` once, then runs the trials in sequence; the engine draws with `random.random()` | monte_carlo_sim.py, gacha_sim.py `pull_helper` |

Labels per simulation (simulations.py):
- (b) `(7899, model name, "unlimited first copy")`
- (c) `(7899, model name, budget type, pulls per patch)`; accounting A and B reuse the same seed, so A and B are paired trials
- (c) example: HSR, Equal pulls, 120 -> seed 9362670174398678328 (computed with the formula above)
- (d) `(7899, model name, "pity at drop")`
- (e) `(7899, model name, "urgent inclusion sensitivity")`
- (f) geometric case `(7899, "geometric")`; the other checks reuse the (b) and (d) samples

### 2.3 Initial conditions
- Every trial starts from a fresh `GachaSystem`: pity 0, `guaranteed` False (no 50/50 guarantee), 0 featured copies, `pull_number` 0, 0 tokens, 0 urgent pulls (gacha_sim.py `__init__`). Matches the proposal's "The first patch starts without an existing pity guarantee".
- (b): pull until the first featured copy; urgent pulls run as in accounting B (`urgent_pull_limit` 10) (simulations.py `unlimited_first_copy_trial`).
- (d), (e): pull until the first top-rarity drop from a regular pull; record its pull number (= pity at the drop) (`pity_at_drop_trial`, `urgent_comparison_trial`).
- (c), patch 1: paid pulls available = pulls per patch. Accounting A: attempts (regular + urgent) capped at the patch budget; before each regular pull, urgent pulls are limited to `min(10, cap - attempts - 1)` so A never overshoots. Accounting B: every paid pull is used and urgent pulls come on top (simulations.py `play_patch`; memory.md, Nguyen's fix `cdd08c9`).
- (c), patch 2: `new_season()` keeps pity, the 50/50 guarantee and tokens; resets `pull_number`, copies, first-copy record, `won_featured_on_regular_pull`, histories and urgent count, so Endfield's 30/60 milestones and 120 guarantee restart (gacha_sim.py `new_season`; ADR-001).
- (c), patch 2 paid pulls: unspent paid pulls from patch 1 are added to patch 2's (`saved_paid_pulls`). Under B and for HSR nothing is ever left. Under A the patch-2 cap is still the new budget only, so Endfield A's saved pulls are never spent; they accumulate in `average_paid_pulls_left` (simulations.py `play_patch`, `two_patch_trial`).
  - Example: Endfield, 80 per patch, A, patch 2: 40.0 paid pulls left (source: results/04_budget_results.csv, Endfield / Equal pulls / 80 / A / 2 / 57.7, average_paid_pulls_left)
- First-copy pull is counted in regular pulls; a first copy won on urgent pulls counts as the regular pull that triggered them (30 or 60) (gacha_sim.py `record_extra_win`; memory.md).

### 2.4 Mathematical description of one pull (for the parameter tables)
Chance of a top-rarity drop on the $k$-th pull since the last top-rarity drop (pity before the pull is $k-1$):

$$p(k) = \begin{cases} \min\left(b + \max(0,\,k-1-s)\,\delta,\ 1\right) & k < H \\ 1 & k = H \end{cases}$$

$b$ = base rate, $s$ = `soft_pity_start` (no bonus when $s$ is None), $\delta$ = `soft_pity_step`, $H$ = hard pity. The first boosted pull is $k = s + 2$ (gacha_sim.py `current_rate`; ADR-001 bug 6).

Featured given a top-rarity drop: 1 if a guarantee is held (HSR only, after a lost 50/50); otherwise $q = 0.5$; with the failsafe, $q = 0.5 + 0.5\cdot\frac{1}{1+n}$ where $n$ = number of other top-rarity characters: $0.5625$ for HSR ($n=7$), $0.5\overline{5}$ (about 55.6%) for Endfield ($n=8$) (gacha_sim.py `wins_featured`).

Endfield extras: on regular pull 120 of a banner, if no featured copy came from a regular pull yet, pull 120 gives the featured character and resets pity; at regular pulls 30 and 60, ten urgent pulls at the base rate $b$ that do not change pity; at 240, 480, ... a token, not a copy (gacha_sim.py `first_featured_guarantee_due`, `urgent_pulls`, `claim_bonus`).

Statistics (monte_carlo_sim.py): chance of the featured character with a Wilson 95% interval ($z = 1.96$); means with mean $\pm 1.96\,\mathrm{SE}$; percentiles with `numpy.percentile`; expected dupes = mean of $\max(\text{copies}-1, 0)$; KS distance = max gap between CDFs; Wasserstein distance = $\sum_i |F(x_i) - G(x_i)|\,(x_{i+1}-x_i)$ on the shared support, in pulls.

### 2.5 Parameter values
| Parameter | HSR | Endfield | Unit | Source |
|---|---|---|---|---|
| `base_rate` $b$ | 0.006 | 0.008 | probability per pull | gacha_sim.py `HSR_params`, `AE_params` |
| `soft_pity_start` $s$ | None (variants 72, 73, 74) | 65 (variant 64) | pity value | gacha_sim.py; simulations.py MODELS |
| `soft_pity_step` $\delta$ | 0.06 | 0.05 | probability per pull | gacha_sim.py |
| `hard_pity` $H$ | 90 | 80 | pulls | gacha_sim.py |
| `featured_prob` $q$ | 0.5 | 0.5 | probability | gacha_sim.py |
| `number_of_other_high_quality_char` $n$ | 7 | 8 | characters | gacha_sim.py |
| `guarantee_after_loss` | True | False | flag | gacha_sim.py |
| `first_featured_guarantee` | None | 120 | regular pulls per banner | gacha_sim.py |
| `bonus_pull` | None | 10 urgent pulls at 30 and 60; token at 240, 480, ..., 2400 | regular pulls | gacha_sim.py |
| `pull_budget` F2P | 100 | 21 | pulls per patch | gacha_sim.py; HSR source uu-top.com (HSR 4.6), Endfield source playerauctions.com (see 4.2) |
| `pull_budget` Monthly Pass | 125 | 31 | pulls per patch | as above |
| Equal budgets | 40, 80, 120, 160, 200, 240 | same | paid pulls per patch | simulations.py `EQUAL_BUDGETS` |
| Accounting versions | A (= B) | A, B | - | simulations.py `ACCOUNTING_VERSIONS` |
| Patches | 2 | 2 | - | simulations.py `PATCH_COUNT` |

### 2.6 Observed data used in (a), (d), (e)
- HSR: `starrailstation_data_2026-12-04/character_banners/completed_character_distribution.json`, 146 completed character banners (142 regular, 4 collaboration), 16,777,012 five-star results at pity 1-90 (README.md).
- Endfield: `trackmypulls_endfield_data_2026-12-04/character_banners/six_star_distribution.json`, all-time Chartered Headhunting six-star histogram, 30,119 observations at pity 1-80; source updated 3 Dec 2026 (Endfield data README).
- Observed per-pull rate in `01_pull_chance.csv` = count at pity $k$ / drops with pity $\ge k$ (simulations.py `hazard_from_counts`).

## 3. Detailed results of the simulations
What this part has to show: the results of each simulation, organised so they can be traced to the setup above (task text; rubric "Model structure", "Quality of writing").

### 3(a) Per-pull chance curves vs observed rate
- HSR baseline model: 0.6% on pulls 1-89, 100% on pull 90 (gacha_sim.py `HSR_params`).
- HSR observed rate, pulls 1-73: mean 0.7%, range 0.676-0.754% (computed from results/01_pull_chance.csv, observed_chance_percent; identical for every HSR model row)
- HSR observed, pull 73: 0.754% (source: results/01_pull_chance.csv, HSR first boost 74 / 73, observed_chance_percent)
- HSR observed, pull 74: 6.706% (source: results/01_pull_chance.csv, HSR first boost 74 / 74, observed_chance_percent)
- HSR observed, pull 75: 12.667% (source: results/01_pull_chance.csv, HSR first boost 74 / 75, observed_chance_percent)
- HSR observed, pull 76: 18.611% (source: results/01_pull_chance.csv, HSR first boost 74 / 76, observed_chance_percent)
- HSR first boost 74 model, pull 75: 12.6% (source: results/01_pull_chance.csv, HSR first boost 74 / 75, model_chance_percent)
- Reading: observed HSR jumps by about 6 points per pull from pull 74, the step the first-boost-74 variant uses; the baseline has no jump.
- Endfield observed rate, pulls 1-65: mean 1.34%, median 1.31%, range 1.018-1.769% vs model 0.8% (computed from results/01_pull_chance.csv, observed_chance_percent)
- Endfield observed, pull 66: 5.5% (source: results/01_pull_chance.csv, Endfield first boost 66 / 66, observed_chance_percent)
- Endfield observed, pull 67: 10.111% (source: results/01_pull_chance.csv, Endfield first boost 66 / 67, observed_chance_percent)
- Endfield baseline model, pull 67: 5.8% = 0.008 + (66 - 65) x 0.05 (gacha_sim.py `current_rate`)
- Endfield observed, pull 73: 27.31% (source: results/01_pull_chance.csv, Endfield first boost 66 / 73, observed_chance_percent)
- Endfield observed, pull 75: 22.567% (source: results/01_pull_chance.csv, Endfield first boost 66 / 75, observed_chance_percent)
- Endfield baseline model, pull 75: 45.8% = 0.008 + 9 x 0.05 (gacha_sim.py `current_rate`)
- Reading: observed Endfield rate peaks near pull 73 then falls, while every model keeps rising to 100% at pull 80. The observed histogram has only 30,119 drops, so late-pity rates rest on few players.
- Suggested figure: `results/01_pull_chance.png` (log scale).

### 3(b) First featured copy, no budget limit (10,000 trials per model)
- HSR, mean regular pulls: 104.3 (source: results/02_first_copy_unlimited.csv, HSR / 103.4, mean)
- HSR first boost 74, mean regular pulls: 93.1 (source: results/02_first_copy_unlimited.csv, HSR first boost 74, mean)
- HSR first boost 75, mean regular pulls: 94.1 (source: results/02_first_copy_unlimited.csv, HSR first boost 75, mean)
- HSR first boost 76, mean regular pulls: 94.9 (source: results/02_first_copy_unlimited.csv, HSR first boost 76, mean)
- HSR 56.25% featured, mean regular pulls: 100.0 (source: results/02_first_copy_unlimited.csv, HSR 56.25% featured, mean)
- Endfield, mean regular pulls: 77.9 (source: results/02_first_copy_unlimited.csv, Endfield / 77.2, mean)
- Endfield first boost 66, mean regular pulls: 77.5 (source: results/02_first_copy_unlimited.csv, Endfield first boost 66, mean)
- Endfield 55.6% featured, mean regular pulls: 74.9 (source: results/02_first_copy_unlimited.csv, Endfield 55.6% featured, mean)
- HSR baseline, median: 90.0 (source: results/02_first_copy_unlimited.csv, HSR / 104.3, median)
- HSR baseline, 90th percentile: 180.0 (source: results/02_first_copy_unlimited.csv, HSR / 104.3, p90)
- HSR first boost 74, 90th percentile: 155.0 (source: results/02_first_copy_unlimited.csv, HSR first boost 74, p90)
- Endfield, 90th percentile: 120.0 (source: results/02_first_copy_unlimited.csv, Endfield / 77.9, p90)
- Endfield, share within 120 pulls: 100.0% (source: results/02_first_copy_unlimited.csv, Endfield / 77.9, percent_within_120_pulls)
- HSR, share within 120 pulls: 67.5% (source: results/02_first_copy_unlimited.csv, HSR / 104.3, percent_within_120_pulls)
- HSR, share within 160 pulls: 78.8% (source: results/02_first_copy_unlimited.csv, HSR / 104.3, percent_within_160_pulls)
- HSR first boost 74, share within 160 pulls: 98.5% (source: results/02_first_copy_unlimited.csv, HSR first boost 74, percent_within_160_pulls)
- Worst cases: 180 regular pulls for HSR (two hard pities: lose the 50/50 at 90, guaranteed at 180), 120 for Endfield (120 guarantee) (simulations.py `FIRST_COPY_CAPS`; 05_validation_checks.csv).

Table 3b. Pulls to first featured copy (source: results/02_first_copy_unlimited.csv; columns mean, mean_low_95, mean_high_95, median, p90, slowest, percent_within_80_pulls, percent_within_120_pulls, percent_within_160_pulls)

| Model | Mean (95% CI) | Median | p90 | Slowest | % within 80 | % within 120 | % within 160 |
|---|---|---|---|---|---|---|---|
| HSR | 104.3 (103.4-105.3) | 90.0 | 180.0 | 180 | 23.0 | 67.5 | 78.8 |
| HSR first boost 74 | 93.1 (92.3-94.0) | 80.0 | 155.0 | 166 | 50.9 | 70.9 | 98.5 |
| HSR first boost 75 | 94.1 (93.3-95.0) | 81.0 | 157.0 | 169 | 47.9 | 70.8 | 96.3 |
| HSR first boost 76 | 94.9 (94.0-95.7) | 82.0 | 159.0 | 174 | 43.3 | 70.5 | 92.9 |
| HSR 56.25% featured | 100.0 (99.0-100.9) | 90.0 | 180.0 | 180 | 25.4 | 70.9 | 81.4 |
| Endfield | 77.9 (77.2-78.6) | 72.0 | 120.0 | 120 | 59.9 | 100.0 | 100.0 |
| Endfield first boost 66 | 77.5 (76.8-78.2) | 71.0 | 120.0 | 120 | 59.7 | 100.0 | 100.0 |
| Endfield 55.6% featured | 74.9 (74.2-75.6) | 72.0 | 120.0 | 120 | 64.6 | 100.0 | 100.0 |

- Suggested figure: `results/02_first_copy_unlimited.png` (cumulative share with a copy; dotted lines at 50% and 90%). Per-pull shares in `results/03_first_copy_distribution.csv`.

### 3(c) Budget experiments (10,000 two-patch trials per model x budget x accounting)

Chance of the featured character, baselines, with Wilson 95% intervals:
- HSR, 40 pulls, patch 1: 11.9% (source: results/04_budget_results.csv, HSR / Equal pulls / 40 / A / 1 / 21.3, chance_of_featured_percent)
- HSR, 40 pulls, patch 2: 13.2% (source: results/04_budget_results.csv, HSR / Equal pulls / 40 / A / 2 / 12.5, chance_of_featured_percent)
- HSR, 80 pulls, patch 1: 23.4% (source: results/04_budget_results.csv, HSR / Equal pulls / 80 / A / 1 / 22.6, chance_of_featured_percent)
- HSR, 80 pulls, patch 2: 69.0% (source: results/04_budget_results.csv, HSR / Equal pulls / 80 / A / 2 / 68.0, chance_of_featured_percent)
- HSR, 120 pulls, patch 1: 66.7% (source: results/04_budget_results.csv, HSR / Equal pulls / 120 / A / 1 / 65.7, chance_of_featured_percent)
- HSR, 120 pulls, patch 2: 85.1% (source: results/04_budget_results.csv, HSR / Equal pulls / 120 / A / 2 / 84.4, chance_of_featured_percent)
- HSR, 160 pulls, patch 1: 78.5% (source: results/04_budget_results.csv, HSR / Equal pulls / 160 / A / 1 / 77.7, chance_of_featured_percent)
- HSR, 160 pulls, patch 2: 97.4% (source: results/04_budget_results.csv, HSR / Equal pulls / 160 / A / 2 / 97.0, chance_of_featured_percent)
- HSR, 200 pulls, patch 1: 100.0% (source: results/04_budget_results.csv, HSR / Equal pulls / 200 / A / 1 / 104.7, chance_of_featured_percent)
- HSR, 200 pulls, patch 2: 100.0% (source: results/04_budget_results.csv, HSR / Equal pulls / 200 / A / 2 / 71.0, chance_of_featured_percent)
- HSR, 240 pulls, patch 1: 100.0% (source: results/04_budget_results.csv, HSR / Equal pulls / 240 / A / 1 / 104.7, chance_of_featured_percent)
- HSR, 240 pulls, patch 2: 100.0% (source: results/04_budget_results.csv, HSR / Equal pulls / 240 / A / 2 / 63.1, chance_of_featured_percent)
- Endfield A, 40 pulls, patch 1: 14.3% (source: results/04_budget_results.csv, Endfield / Equal pulls / 40 / A / 1 / 15.0, chance_of_featured_percent)
- Endfield A, 40 pulls, patch 2: 15.0% (source: results/04_budget_results.csv, Endfield / Equal pulls / 40 / A / 2 / 14.3, chance_of_featured_percent)
- Endfield B, 40 pulls, patch 1: 17.6% (source: results/04_budget_results.csv, Endfield / Equal pulls / 40 / B / 1 / 16.9, chance_of_featured_percent)
- Endfield B, 40 pulls, patch 2: 45.8% (source: results/04_budget_results.csv, Endfield / Equal pulls / 40 / B / 2 / 44.8, chance_of_featured_percent)
- Endfield A, 80 pulls, patch 1: 27.6% (source: results/04_budget_results.csv, Endfield / Equal pulls / 80 / A / 1 / 26.8, chance_of_featured_percent)
- Endfield A, 80 pulls, patch 2: 57.7% (source: results/04_budget_results.csv, Endfield / Equal pulls / 80 / A / 2 / 56.7, chance_of_featured_percent)
- Endfield B, 80 pulls, patch 1: 59.3% (source: results/04_budget_results.csv, Endfield / Equal pulls / 80 / B / 1 / 58.3, chance_of_featured_percent)
- Endfield B, 80 pulls, patch 2: 60.8% (source: results/04_budget_results.csv, Endfield / Equal pulls / 80 / B / 2 / 59.9, chance_of_featured_percent)
- Endfield A, 120 pulls, patch 1: 63.6% (source: results/04_budget_results.csv, Endfield / Equal pulls / 120 / A / 1 / 62.6, chance_of_featured_percent)
- Endfield A, 120 pulls, patch 2: 68.1% (source: results/04_budget_results.csv, Endfield / Equal pulls / 120 / A / 2 / 67.2, chance_of_featured_percent)
- Endfield B, 120 pulls, patch 1: 100.0% (source: results/04_budget_results.csv, Endfield / Equal pulls / 120 / B / 1 / 78.5, chance_of_featured_percent)
- Endfield B, 120 pulls, patch 2: 100.0% (source: results/04_budget_results.csv, Endfield / Equal pulls / 120 / B / 2 / 69.0, chance_of_featured_percent)
- Endfield A, 160 pulls, patch 1: 100.0% (source: results/04_budget_results.csv, Endfield / Equal pulls / 160 / A / 1 / 78.0, chance_of_featured_percent)
- Endfield A, 160 pulls, patch 2: 100.0% (source: results/04_budget_results.csv, Endfield / Equal pulls / 160 / A / 2 / 65.2, chance_of_featured_percent)
- Endfield B, 160 pulls, patch 1: 100.0% (source: results/04_budget_results.csv, Endfield / Equal pulls / 160 / B / 1 / 78.4, chance_of_featured_percent)
- Endfield B, 160 pulls, patch 2: 100.0% (source: results/04_budget_results.csv, Endfield / Equal pulls / 160 / B / 2 / 64.8, chance_of_featured_percent)
- Endfield A, 200 pulls, patch 1: 100.0% (source: results/04_budget_results.csv, Endfield / Equal pulls / 200 / A / 1 / 78.5, chance_of_featured_percent)
- Endfield A, 200 pulls, patch 2: 100.0% (source: results/04_budget_results.csv, Endfield / Equal pulls / 200 / A / 2 / 62.2, chance_of_featured_percent)
- Endfield B, 200 pulls, patch 1: 100.0% (source: results/04_budget_results.csv, Endfield / Equal pulls / 200 / B / 1 / 78.8, chance_of_featured_percent)
- Endfield B, 200 pulls, patch 2: 100.0% (source: results/04_budget_results.csv, Endfield / Equal pulls / 200 / B / 2 / 65.4, chance_of_featured_percent)
- Endfield A, 240 pulls, patch 1: 100.0% (source: results/04_budget_results.csv, Endfield / Equal pulls / 240 / A / 1 / 78.6, chance_of_featured_percent)
- Endfield A, 240 pulls, patch 2: 100.0% (source: results/04_budget_results.csv, Endfield / Equal pulls / 240 / A / 2 / 66.3, chance_of_featured_percent)
- Endfield B, 240 pulls, patch 1: 100.0% (source: results/04_budget_results.csv, Endfield / Equal pulls / 240 / B / 1 / 78.8, chance_of_featured_percent)
- Endfield B, 240 pulls, patch 2: 100.0% (source: results/04_budget_results.csv, Endfield / Equal pulls / 240 / B / 2 / 63.4, chance_of_featured_percent)

Table 3c-1. Chance of the featured character, % (Wilson 95% CI), baselines (source: results/04_budget_results.csv, budget_type = Equal pulls; columns chance_of_featured_percent, chance_low_95_percent, chance_high_95_percent)

| Pulls per patch | HSR (A = B) patch 1 | HSR patch 2 | Endfield A patch 1 | Endfield A patch 2 | Endfield B patch 1 | Endfield B patch 2 |
|---|---|---|---|---|---|---|
| 40 | 11.9 (11.3-12.6) | 13.2 (12.5-13.9) | 14.3 (13.7-15.0) | 15.0 (14.3-15.7) | 17.6 (16.9-18.4) | 45.8 (44.8-46.8) |
| 80 | 23.4 (22.6-24.3) | 69.0 (68.0-69.8) | 27.6 (26.8-28.5) | 57.7 (56.7-58.6) | 59.3 (58.3-60.2) | 60.8 (59.9-61.8) |
| 120 | 66.7 (65.7-67.6) | 85.1 (84.4-85.8) | 63.6 (62.6-64.5) | 68.1 (67.2-69.0) | 100.0 (100.0-100.0) | 100.0 (100.0-100.0) |
| 160 | 78.5 (77.7-79.3) | 97.4 (97.0-97.7) | 100.0 (100.0-100.0) | 100.0 (100.0-100.0) | 100.0 (100.0-100.0) | 100.0 (100.0-100.0) |
| 200 | 100.0 (100.0-100.0) | 100.0 (100.0-100.0) | 100.0 (100.0-100.0) | 100.0 (100.0-100.0) | 100.0 (100.0-100.0) | 100.0 (100.0-100.0) |
| 240 | 100.0 (100.0-100.0) | 100.0 (100.0-100.0) | 100.0 (100.0-100.0) | 100.0 (100.0-100.0) | 100.0 (100.0-100.0) | 100.0 (100.0-100.0) |

Table 3c-2. Chance of the featured character, all models, % as patch 1 / patch 2 (source: results/04_budget_results.csv, budget_type = Equal pulls; column chance_of_featured_percent; CIs in the CSV, all half-widths at most about 1 point)

| Model | 40 | 80 | 120 | 160 | 200 | 240 |
|---|---|---|---|---|---|---|
| HSR | 11.9 / 13.2 | 23.4 / 69.0 | 66.7 / 85.1 | 78.5 / 97.4 | 100.0 / 100.0 | 100.0 / 100.0 |
| HSR first boost 74 | 12.0 / 40.4 | 51.6 / 78.1 | 70.4 / 93.8 | 98.5 / 100.0 | 100.0 / 100.0 | 100.0 / 100.0 |
| HSR first boost 75 | 12.2 / 36.9 | 48.3 / 76.2 | 70.4 / 92.9 | 96.2 / 99.8 | 100.0 / 100.0 | 100.0 / 100.0 |
| HSR first boost 76 | 11.1 / 33.1 | 43.4 / 74.8 | 70.4 / 91.3 | 92.9 / 99.2 | 100.0 / 100.0 | 100.0 / 100.0 |
| HSR 56.25% featured | 13.3 / 14.1 | 25.1 / 71.4 | 70.7 / 85.5 | 80.9 / 98.0 | 100.0 / 100.0 | 100.0 / 100.0 |
| Endfield (A) | 14.3 / 15.0 | 27.6 / 57.7 | 63.6 / 68.1 | 100.0 / 100.0 | 100.0 / 100.0 | 100.0 / 100.0 |
| Endfield (B) | 17.6 / 45.8 | 59.3 / 60.8 | 100.0 / 100.0 | 100.0 / 100.0 | 100.0 / 100.0 | 100.0 / 100.0 |
| Endfield first boost 66 (A) | 14.4 / 15.3 | 28.0 / 58.3 | 64.2 / 68.0 | 100.0 / 100.0 | 100.0 / 100.0 | 100.0 / 100.0 |
| Endfield first boost 66 (B) | 18.1 / 47.0 | 59.4 / 61.4 | 100.0 / 100.0 | 100.0 / 100.0 | 100.0 / 100.0 | 100.0 / 100.0 |
| Endfield 55.6% featured (A) | 16.4 / 16.2 | 30.6 / 63.6 | 69.1 / 73.2 | 100.0 / 100.0 | 100.0 / 100.0 | 100.0 / 100.0 |
| Endfield 55.6% featured (B) | 20.3 / 50.3 | 64.4 / 68.1 | 100.0 / 100.0 | 100.0 / 100.0 | 100.0 / 100.0 | 100.0 / 100.0 |

Table 3c-3. Expected duplicates (mean of max(copies - 1, 0)) as patch 1 / patch 2 (source: results/04_budget_results.csv, budget_type = Equal pulls; column expected_dupes; 95% CI in expected_dupes_low_95 / expected_dupes_high_95)

| Model | 40 | 80 | 120 | 160 | 200 | 240 |
|---|---|---|---|---|---|---|
| HSR | 0.006 / 0.007 | 0.026 / 0.116 | 0.131 / 0.249 | 0.275 / 0.644 | 0.595 / 0.856 | 0.901 / 1.316 |
| HSR first boost 74 | 0.008 / 0.01 | 0.031 / 0.096 | 0.163 / 0.423 | 0.431 / 0.652 | 0.753 / 1.162 | 1.216 / 1.546 |
| HSR first boost 75 | 0.009 / 0.009 | 0.034 / 0.102 | 0.161 / 0.405 | 0.412 / 0.662 | 0.741 / 1.122 | 1.195 / 1.506 |
| HSR first boost 76 | 0.007 / 0.008 | 0.033 / 0.103 | 0.159 / 0.372 | 0.388 / 0.687 | 0.72 / 1.079 | 1.135 / 1.534 |
| HSR 56.25% featured | 0.009 / 0.01 | 0.036 / 0.138 | 0.152 / 0.272 | 0.323 / 0.694 | 0.685 / 0.947 | 1.005 / 1.404 |
| Endfield (A) | 0.011 / 0.01 | 0.045 / 0.131 | 0.188 / 0.256 | 0.431 / 0.565 | 0.765 / 0.929 | 1.166 / 1.285 |
| Endfield (B) | 0.018 / 0.039 | 0.113 / 0.148 | 0.306 / 0.387 | 0.612 / 0.728 | 0.979 / 1.125 | 1.326 / 1.471 |
| Endfield first boost 66 (A) | 0.012 / 0.011 | 0.045 / 0.133 | 0.185 / 0.256 | 0.458 / 0.56 | 0.747 / 0.953 | 1.187 / 1.299 |
| Endfield first boost 66 (B) | 0.018 / 0.041 | 0.118 / 0.147 | 0.292 / 0.392 | 0.625 / 0.727 | 0.999 / 1.124 | 1.333 / 1.48 |
| Endfield 55.6% featured (A) | 0.014 / 0.014 | 0.055 / 0.162 | 0.219 / 0.308 | 0.503 / 0.689 | 0.871 / 1.069 | 1.337 / 1.451 |
| Endfield 55.6% featured (B) | 0.02 / 0.05 | 0.134 / 0.183 | 0.343 / 0.466 | 0.712 / 0.842 | 1.11 / 1.283 | 1.499 / 1.669 |

Expected dupes, baselines, cited:
- HSR, 120 pulls, patch 1: 0.131 (source: results/04_budget_results.csv, HSR / Equal pulls / 120 / A / 1 / 66.7, expected_dupes)
- HSR, 160 pulls, patch 1: 0.275 (source: results/04_budget_results.csv, HSR / Equal pulls / 160 / A / 1 / 78.5, expected_dupes)
- HSR, 240 pulls, patch 1: 0.901 (source: results/04_budget_results.csv, HSR / Equal pulls / 240 / A / 1 / 104.7, expected_dupes)
- Endfield A, 120 pulls, patch 1: 0.188 (source: results/04_budget_results.csv, Endfield / Equal pulls / 120 / A / 1 / 63.6, expected_dupes)
- Endfield B, 120 pulls, patch 1: 0.306 (source: results/04_budget_results.csv, Endfield / Equal pulls / 120 / B / 1 / 78.5, expected_dupes)
- Endfield A, 160 pulls, patch 1: 0.431 (source: results/04_budget_results.csv, Endfield / Equal pulls / 160 / A / 1 / 78.0, expected_dupes)
- Endfield B, 160 pulls, patch 1: 0.612 (source: results/04_budget_results.csv, Endfield / Equal pulls / 160 / B / 1 / 78.4, expected_dupes)
- Endfield A, 240 pulls, patch 1: 1.166 (source: results/04_budget_results.csv, Endfield / Equal pulls / 240 / A / 1 / 78.6, expected_dupes)
- Endfield B, 240 pulls, patch 1: 1.326 (source: results/04_budget_results.csv, Endfield / Equal pulls / 240 / B / 1 / 78.8, expected_dupes)

Pulls actually made (attempts = regular + urgent), Endfield, patch 1:
- Endfield A, 40 pulls: 40.0 (source: results/04_budget_results.csv, Endfield / Equal pulls / 40 / A / 1 / 14.3, average_pulls_made)
- Endfield B, 40 pulls: 50.0 (source: results/04_budget_results.csv, Endfield / Equal pulls / 40 / B / 1 / 17.6, average_pulls_made)
- Endfield A, 120 pulls: 120.0 (source: results/04_budget_results.csv, Endfield / Equal pulls / 120 / A / 1 / 63.6, average_pulls_made)
- Endfield B, 120 pulls: 140.0 (source: results/04_budget_results.csv, Endfield / Equal pulls / 120 / B / 1 / 78.5, average_pulls_made)
- Endfield A, 120 pulls, average urgent pulls: 20.0 (source: results/04_budget_results.csv, Endfield / Equal pulls / 120 / A / 1 / 63.6, average_urgent_pulls)

Copy distribution examples (share of trials ending with 0 / 1 / 2 / 3+ copies), patch 1, 120 pulls:
- HSR A, 0 copies: 33.3% (source: results/04_budget_results.csv, HSR / Equal pulls / 120 / A / 1 / 66.7, percent_0_copies)
- HSR A, 2 copies: 10.8% (source: results/04_budget_results.csv, HSR / Equal pulls / 120 / A / 1 / 66.7, percent_2_copies)
- Endfield A, 0 copies: 36.4% (source: results/04_budget_results.csv, Endfield / Equal pulls / 120 / A / 1 / 63.6, percent_0_copies)
- Endfield A, 2 copies: 13.5% (source: results/04_budget_results.csv, Endfield / Equal pulls / 120 / A / 1 / 63.6, percent_2_copies)
- Endfield B, 0 copies: 0.0% (source: results/04_budget_results.csv, Endfield / Equal pulls / 120 / B / 1 / 78.5, percent_0_copies)
- Endfield B, 2 copies: 21.0% (source: results/04_budget_results.csv, Endfield / Equal pulls / 120 / B / 1 / 78.5, percent_2_copies)

Key contrasts (equal pulls):
- Endfield B, 120 pulls, patch 1: 100.0% (source: results/04_budget_results.csv, Endfield / Equal pulls / 120 / B / 1 / 78.5, chance_of_featured_percent)
- Endfield A, 120 pulls, patch 1: 63.6% (source: results/04_budget_results.csv, Endfield / Equal pulls / 120 / A / 1 / 62.6, chance_of_featured_percent)
- Why: B spends 120 paid pulls plus 20 urgent pulls, so it always reaches regular pull 120 and the guarantee; A stops at 100 regular pulls (ADR-003).
- Endfield B, 80 pulls, patch 1: 59.3% (source: results/04_budget_results.csv, Endfield / Equal pulls / 80 / B / 1 / 58.3, chance_of_featured_percent)
- Endfield A, 80 pulls, patch 1: 27.6% (source: results/04_budget_results.csv, Endfield / Equal pulls / 80 / A / 1 / 26.8, chance_of_featured_percent)
- HSR, 80 pulls, patch 1: 23.4% (source: results/04_budget_results.csv, HSR / Equal pulls / 80 / A / 1 / 22.6, chance_of_featured_percent)
- HSR first boost 74, 80 pulls, patch 1: 51.6% (source: results/04_budget_results.csv, HSR first boost 74 / Equal pulls / 80 / A / 1, chance_of_featured_percent)
- HSR, 160 pulls, patch 1: 78.5% (source: results/04_budget_results.csv, HSR / Equal pulls / 160 / A / 1 / 77.7, chance_of_featured_percent)
- HSR first boost 74, 160 pulls, patch 1: 98.5% (source: results/04_budget_results.csv, HSR first boost 74 / Equal pulls / 160 / A / 1, chance_of_featured_percent)
- HSR first boost 76, 160 pulls, patch 1: 92.9% (source: results/04_budget_results.csv, HSR first boost 76 / Equal pulls / 160 / A / 1, chance_of_featured_percent)
- HSR 56.25% featured, 120 pulls, patch 1: 70.7% (source: results/04_budget_results.csv, HSR 56.25% featured / Equal pulls / 120 / A / 1, chance_of_featured_percent)
- Endfield 55.6% featured A, 120 pulls, patch 1: 69.1% (source: results/04_budget_results.csv, Endfield 55.6% featured / Equal pulls / 120 / A / 1, chance_of_featured_percent)
- HSR, 120 pulls, patch 2 (pity and guarantee carried): 85.1% (source: results/04_budget_results.csv, HSR / Equal pulls / 120 / A / 2 / 84.4, chance_of_featured_percent)
- HSR, 120 pulls, unspent paid pulls after patch 2: 0.0 (source: results/04_budget_results.csv, HSR / Equal pulls / 120 / A / 2 / 85.1, average_paid_pulls_left)
- So the HSR patch-1 -> patch-2 gain comes from carried pity and the 50/50 guarantee, not from saved pulls (none are left).
- HSR, 80 pulls, patch 2: 69.0% (source: results/04_budget_results.csv, HSR / Equal pulls / 80 / A / 2 / 68.0, chance_of_featured_percent)
- Endfield A, 80 pulls, patch 2: 57.7% (source: results/04_budget_results.csv, Endfield / Equal pulls / 80 / A / 2 / 56.7, chance_of_featured_percent)
- Endfield B, 40 pulls, patch 2: 45.8% (source: results/04_budget_results.csv, Endfield / Equal pulls / 40 / B / 2 / 44.8, chance_of_featured_percent)
- Smallest equal budget giving at least 90% in patch 1 (from Table 3c-2): HSR 200; HSR first boost 74 / 75 / 76 160; HSR 56.25% featured 200; Endfield A 160; Endfield B 120 (both Endfield variants the same).

Income budgets (pulls per patch from gacha_sim.py `pull_budget`):
- HSR F2P (100/patch), patch 1: 59.5% (source: results/04_budget_results.csv, HSR / F2P / 100 / A / 1 / 58.5, chance_of_featured_percent)
- HSR F2P (100/patch), patch 2: 79.8% (source: results/04_budget_results.csv, HSR / F2P / 100 / A / 2 / 79.0, chance_of_featured_percent)
- HSR Monthly Pass (125/patch), patch 1: 68.7% (source: results/04_budget_results.csv, HSR / Monthly Pass / 125 / A / 1 / 67.7, chance_of_featured_percent)
- HSR Monthly Pass (125/patch), patch 2: 86.6% (source: results/04_budget_results.csv, HSR / Monthly Pass / 125 / A / 2 / 85.9, chance_of_featured_percent)
- Endfield A F2P (21/patch), patch 1: 7.9% (source: results/04_budget_results.csv, Endfield / F2P / 21 / A / 1 / 10.6, chance_of_featured_percent)
- Endfield A F2P (21/patch), patch 2: 8.6% (source: results/04_budget_results.csv, Endfield / F2P / 21 / A / 2 / 9.2, chance_of_featured_percent)
- Endfield B F2P (21/patch), patch 1: 7.9% (source: results/04_budget_results.csv, Endfield / F2P / 21 / B / 1 / 10.6, chance_of_featured_percent)
- Endfield B F2P (21/patch), patch 2: 8.6% (source: results/04_budget_results.csv, Endfield / F2P / 21 / B / 2 / 9.2, chance_of_featured_percent)
- Endfield A Monthly Pass (31/patch), patch 1: 12.2% (source: results/04_budget_results.csv, Endfield / Monthly Pass / 31 / A / 1 / 12.8, chance_of_featured_percent)
- Endfield A Monthly Pass (31/patch), patch 2: 12.0% (source: results/04_budget_results.csv, Endfield / Monthly Pass / 31 / A / 2 / 11.4, chance_of_featured_percent)
- Endfield B Monthly Pass (31/patch), patch 1: 15.4% (source: results/04_budget_results.csv, Endfield / Monthly Pass / 31 / B / 1 / 14.7, chance_of_featured_percent)
- Endfield B Monthly Pass (31/patch), patch 2: 15.7% (source: results/04_budget_results.csv, Endfield / Monthly Pass / 31 / B / 2 / 16.4, chance_of_featured_percent)
- HSR first boost 74, Monthly Pass, patch 2: 94.7% (source: results/04_budget_results.csv, HSR first boost 74 / Monthly Pass / 125 / A / 2, chance_of_featured_percent)
- HSR Monthly Pass, patch 2, expected dupes: 0.278 (source: results/04_budget_results.csv, HSR / Monthly Pass / 125 / A / 2 / 86.6, expected_dupes)
- Endfield F2P: A = B because 21 regular pulls never reach the first milestone at 30. Monthly Pass A allows 30 regular + 1 urgent pull; B runs 31 regular + 10 urgent (ADR-003; simulations.py `play_patch`).

Table 3c-4. Income budgets, % chance (95% CI) and expected dupes (source: results/04_budget_results.csv; columns chance_of_featured_percent, chance_low_95_percent, chance_high_95_percent, expected_dupes)

| Model | Budget | Pulls/patch | Acct | Patch 1 chance | Patch 2 chance | Patch 1 dupes | Patch 2 dupes |
|---|---|---|---|---|---|---|---|
| HSR | F2P | 100 | A = B | 59.5 (58.5-60.4) | 79.8 (79.0-80.5) | 0.069 | 0.133 |
| HSR | Monthly Pass | 125 | A = B | 68.7 (67.7-69.6) | 86.6 (85.9-87.2) | 0.141 | 0.278 |
| HSR first boost 74 | F2P | 100 | A = B | 63.6 (62.7-64.6) | 83.1 (82.3-83.8) | 0.091 | 0.194 |
| HSR first boost 74 | Monthly Pass | 125 | A = B | 72.3 (71.4-73.2) | 94.7 (94.3-95.2) | 0.176 | 0.463 |
| HSR first boost 75 | F2P | 100 | A = B | 62.8 (61.9-63.8) | 82.7 (82.0-83.5) | 0.095 | 0.188 |
| HSR first boost 75 | Monthly Pass | 125 | A = B | 71.7 (70.8-72.6) | 95.2 (94.8-95.6) | 0.178 | 0.46 |
| HSR first boost 76 | F2P | 100 | A = B | 62.5 (61.5-63.4) | 82.3 (81.5-83.0) | 0.085 | 0.179 |
| HSR first boost 76 | Monthly Pass | 125 | A = B | 71.1 (70.2-72.0) | 94.1 (93.6-94.6) | 0.18 | 0.442 |
| HSR 56.25% featured | F2P | 100 | A = B | 65.1 (64.2-66.0) | 81.2 (80.4-81.9) | 0.081 | 0.155 |
| HSR 56.25% featured | Monthly Pass | 125 | A = B | 72.4 (71.6-73.3) | 86.9 (86.2-87.5) | 0.172 | 0.311 |
| Endfield | F2P | 21 | A | 7.9 (7.4-8.4) | 8.6 (8.1-9.2) | 0.004 | 0.005 |
| Endfield | F2P | 21 | B | 7.9 (7.4-8.4) | 8.6 (8.1-9.2) | 0.004 | 0.005 |
| Endfield | Monthly Pass | 31 | A | 12.2 (11.6-12.8) | 12.0 (11.4-12.7) | 0.006 | 0.007 |
| Endfield | Monthly Pass | 31 | B | 15.4 (14.7-16.1) | 15.7 (15.0-16.4) | 0.011 | 0.011 |
| Endfield first boost 66 | F2P | 21 | A | 7.9 (7.4-8.5) | 7.9 (7.3-8.4) | 0.003 | 0.003 |
| Endfield first boost 66 | F2P | 21 | B | 7.9 (7.4-8.5) | 7.9 (7.3-8.4) | 0.003 | 0.003 |
| Endfield first boost 66 | Monthly Pass | 31 | A | 11.6 (11.0-12.3) | 11.8 (11.2-12.4) | 0.007 | 0.007 |
| Endfield first boost 66 | Monthly Pass | 31 | B | 15.2 (14.5-16.0) | 15.1 (14.5-15.9) | 0.013 | 0.014 |
| Endfield 55.6% featured | F2P | 21 | A | 8.7 (8.2-9.3) | 8.4 (7.9-9.0) | 0.004 | 0.004 |
| Endfield 55.6% featured | F2P | 21 | B | 8.7 (8.2-9.3) | 8.4 (7.9-9.0) | 0.004 | 0.004 |
| Endfield 55.6% featured | Monthly Pass | 31 | A | 13.1 (12.5-13.8) | 12.8 (12.2-13.5) | 0.009 | 0.009 |
| Endfield 55.6% featured | Monthly Pass | 31 | B | 17.0 (16.3-17.7) | 16.5 (15.8-17.3) | 0.015 | 0.016 |

- Suggested figure: `results/04_budget_results.png` (equal pulls, patch 1 and 2; Endfield solid = A, dashed = B).

### 3(d) Observed pity comparison (100,000 simulated drops per model)
Smaller distance = closer to the tracker histogram.
- HSR, Wasserstein: 9.678 pulls (source: results/06_pity_comparison.csv, HSR / 69.76, wasserstein_distance_pulls)
- HSR, KS: 0.5994 (source: results/06_pity_comparison.csv, HSR / 69.76, ks_distance)
- HSR first boost 74, Wasserstein: 2.296 pulls (source: results/06_pity_comparison.csv, HSR first boost 74, wasserstein_distance_pulls)
- HSR first boost 74, KS: 0.0465 (source: results/06_pity_comparison.csv, HSR first boost 74, ks_distance)
- HSR first boost 75, Wasserstein: 2.926 pulls (source: results/06_pity_comparison.csv, HSR first boost 75, wasserstein_distance_pulls)
- HSR first boost 75, KS: 0.1284 (source: results/06_pity_comparison.csv, HSR first boost 75, ks_distance)
- HSR first boost 76, Wasserstein: 3.494 pulls (source: results/06_pity_comparison.csv, HSR first boost 76, wasserstein_distance_pulls)
- HSR first boost 76, KS: 0.2228 (source: results/06_pity_comparison.csv, HSR first boost 76, ks_distance)
- HSR 56.25% featured, Wasserstein: 9.646 pulls (source: results/06_pity_comparison.csv, HSR 56.25% featured, wasserstein_distance_pulls)
- HSR 56.25% featured, KS: 0.6007 (source: results/06_pity_comparison.csv, HSR 56.25% featured, ks_distance)
- Endfield, Wasserstein: 8.103 pulls (source: results/06_pity_comparison.csv, Endfield / 54.57, wasserstein_distance_pulls)
- Endfield, KS: 0.2029 (source: results/06_pity_comparison.csv, Endfield / 54.57, ks_distance)
- Endfield first boost 66, Wasserstein: 7.496 pulls (source: results/06_pity_comparison.csv, Endfield first boost 66, wasserstein_distance_pulls)
- Endfield first boost 66, KS: 0.1766 (source: results/06_pity_comparison.csv, Endfield first boost 66, ks_distance)
- Endfield 55.6% featured, Wasserstein: 8.093 pulls (source: results/06_pity_comparison.csv, Endfield 55.6% featured, wasserstein_distance_pulls)
- Endfield 55.6% featured, KS: 0.2033 (source: results/06_pity_comparison.csv, Endfield 55.6% featured, ks_distance)
- HSR observed average pity at a five-star: 60.08 (source: results/06_pity_comparison.csv, HSR / 69.76, observed_average_pity)
- HSR baseline simulated average pity: 69.76 (source: results/06_pity_comparison.csv, HSR / 0.5994, simulated_average_pity)
- HSR first boost 74 simulated average pity: 62.37 (source: results/06_pity_comparison.csv, HSR first boost 74, simulated_average_pity)
- Endfield observed average pity at a six-star: 46.6 (source: results/06_pity_comparison.csv, Endfield / 54.57, observed_average_pity)
- Endfield first boost 66 simulated average pity: 53.82 (source: results/06_pity_comparison.csv, Endfield first boost 66, simulated_average_pity)
- Closest variant by both distances: HSR first boost 74; Endfield first boost 66 (00_headline_numbers.txt marks both "closest").
- The failsafe variants barely move the pity distance (it changes which character drops, not when).

Table 3d. Pity at a top-rarity drop, simulated vs observed (source: results/06_pity_comparison.csv; columns first_boosted_pull, simulated_average_pity, observed_average_pity, ks_distance, wasserstein_distance_pulls)

| Model | First boosted pull | Simulated avg pity | Observed avg pity | KS | Wasserstein (pulls) |
|---|---|---|---|---|---|
| HSR | none | 69.76 | 60.08 | 0.5994 | 9.678 |
| HSR first boost 74 | 74 | 62.37 | 60.08 | 0.0465 | 2.296 |
| HSR first boost 75 | 75 | 63.0 | 60.08 | 0.1284 | 2.926 |
| HSR first boost 76 | 76 | 63.57 | 60.08 | 0.2228 | 3.494 |
| HSR 56.25% featured | none | 69.72 | 60.08 | 0.6007 | 9.646 |
| Endfield | 67 | 54.57 | 46.6 | 0.2029 | 8.103 |
| Endfield first boost 66 | 66 | 53.82 | 46.6 | 0.1766 | 7.496 |
| Endfield 55.6% featured | 67 | 54.56 | 46.6 | 0.2033 | 8.093 |

- Suggested figure: `results/06_pity_comparison.png`.

### 3(e) Endfield urgent-pull counting comparison (exploratory, 100,000 paired trials per model)
- Excluded = regular-pull wait to the first regular six-star; Included immediately = every regular and urgent attempt in order until the first six-star of either kind (ADR-003 "Still open"; simulations.py `urgent_comparison_trial`).
- Endfield, Excluded, mean wait: 54.585 (source: results/07_urgent_pull_comparison.csv, Endfield / Excluded, mean_wait)
- Endfield, Excluded, Wasserstein: 8.121 (source: results/07_urgent_pull_comparison.csv, Endfield / Excluded, wasserstein_distance)
- Endfield, Excluded, KS: 0.2021 (source: results/07_urgent_pull_comparison.csv, Endfield / Excluded, ks_distance)
- Endfield, Included immediately, mean wait: 65.09 (source: results/07_urgent_pull_comparison.csv, Endfield / Included immediately, mean_wait)
- Endfield, Included immediately, Wasserstein: 18.492 (source: results/07_urgent_pull_comparison.csv, Endfield / Included immediately, wasserstein_distance)
- Endfield, Included immediately, KS: 0.5273 (source: results/07_urgent_pull_comparison.csv, Endfield / Included immediately, ks_distance)
- Endfield first boost 66, Excluded, mean wait: 53.995 (source: results/07_urgent_pull_comparison.csv, Endfield first boost 66 / Excluded, mean_wait)
- Endfield first boost 66, Excluded, Wasserstein: 7.663 (source: results/07_urgent_pull_comparison.csv, Endfield first boost 66 / Excluded, wasserstein_distance)
- Endfield first boost 66, Excluded, KS: 0.1796 (source: results/07_urgent_pull_comparison.csv, Endfield first boost 66 / Excluded, ks_distance)
- Endfield first boost 66, Included immediately, mean wait: 64.545 (source: results/07_urgent_pull_comparison.csv, Endfield first boost 66 / Included immediately, mean_wait)
- Endfield first boost 66, Included immediately, Wasserstein: 17.948 (source: results/07_urgent_pull_comparison.csv, Endfield first boost 66 / Included immediately, wasserstein_distance)
- Endfield first boost 66, Included immediately, KS: 0.5274 (source: results/07_urgent_pull_comparison.csv, Endfield first boost 66 / Included immediately, ks_distance)
- Endfield 55.6% featured, Excluded, mean wait: 54.444 (source: results/07_urgent_pull_comparison.csv, Endfield 55.6% featured / Excluded, mean_wait)
- Endfield 55.6% featured, Excluded, Wasserstein: 7.982 (source: results/07_urgent_pull_comparison.csv, Endfield 55.6% featured / Excluded, wasserstein_distance)
- Endfield 55.6% featured, Excluded, KS: 0.2004 (source: results/07_urgent_pull_comparison.csv, Endfield 55.6% featured / Excluded, ks_distance)
- Endfield 55.6% featured, Included immediately, mean wait: 64.886 (source: results/07_urgent_pull_comparison.csv, Endfield 55.6% featured / Included immediately, mean_wait)
- Endfield 55.6% featured, Included immediately, Wasserstein: 18.289 (source: results/07_urgent_pull_comparison.csv, Endfield 55.6% featured / Included immediately, wasserstein_distance)
- Endfield 55.6% featured, Included immediately, KS: 0.5248 (source: results/07_urgent_pull_comparison.csv, Endfield 55.6% featured / Included immediately, ks_distance)
- Longest wait, Endfield: 80 regular pulls excluded, 100 attempts included (computed from results/07_urgent_pull_distributions.csv)
- Status column for every row: "exploratory: tracker counting convention unverified" (07_urgent_pull_comparison.csv). A closer fit does not establish the site's convention (ADR-003).

Table 3e (source: results/07_urgent_pull_comparison.csv; columns mean_wait, ks_distance, wasserstein_distance)

| Model | Urgent pulls | Unit | Mean wait | KS | Wasserstein |
|---|---|---|---|---|---|
| Endfield | Excluded | regular pulls | 54.585 | 0.2021 | 8.121 |
| Endfield | Included immediately | total attempts | 65.09 | 0.5273 | 18.492 |
| Endfield first boost 66 | Excluded | regular pulls | 53.995 | 0.1796 | 7.663 |
| Endfield first boost 66 | Included immediately | total attempts | 64.545 | 0.5274 | 17.948 |
| Endfield 55.6% featured | Excluded | regular pulls | 54.444 | 0.2004 | 7.982 |
| Endfield 55.6% featured | Included immediately | total attempts | 64.886 | 0.5248 | 18.289 |

- Suggested figure: `results/07_urgent_pull_comparison.png`.

### 3(f) Validation runs
- 36 of 36 checks PASS (results/05_validation_checks.csv; 00_headline_numbers.txt).
- Geometric case (no pity, 2% per pull, 50 pulls): exact 1 - 0.98^50 = 0.6358; simulated 0.6361 (95% 0.6314-0.6408) (results/05_validation_checks.csv, first row).
- Per model: longest wait <= hard pity; average pity at a drop vs the exact value $\sum_{k=1}^{H}\prod_{j<k}(1-p(j))$ within 4 standard errors; first boosted pull = s + 2; slowest first copy <= 180 (HSR) / 120 (Endfield) (simulations.py `model_checks`, `exact_average_pity`).
- Example: HSR exact average pity 69.7, simulated 69.76; Endfield 54.47 vs 54.57 (results/05_validation_checks.csv).
- Accounting: A never exceeds its budget (max over budget 0); B leaves no paid pulls unspent (0); B never makes fewer attempts than the budget (results/05_validation_checks.csv, last three rows).
- ADR-001 has earlier engine-level checks (featured share, guarantee after a loss 2,359 of 2,359, new_season carryover) for Task 2's testing section.

## 4. What do you conclude or recommend based on your simulations?
What this part has to show: conclusions and recommendations that follow from the results (task text).

### 4.1 Candidate takeaways **[Group decides wording and which to keep]**
- Budget for about 90% chance in one patch: HSR needs 200 equal pulls under the baseline (78.5% at 160), but 160 under any soft-pity variant; Endfield needs 120 if urgent pulls are on top (B), 160 if they count against the budget (A). Source: Table 3c-2.
- Endfield's 120 guarantee caps the worst case at 120 regular pulls vs 180 for HSR; mean first copy 77.9 vs 104.3 pulls. Source: Table 3b.
- Below the guarantee Endfield is only slightly ahead: at 80 pulls Endfield A 27.6% vs HSR 23.4%; the 120 guarantee and the urgent pulls together decide whether 120 paid pulls is enough (A 63.6% vs B 100.0%). Source: Table 3c-1.
- Value of carrying over / saving: in HSR, carried pity and the 50/50 guarantee raise the 120-pull chance from 66.7% (patch 1) to 85.1% (patch 2). In Endfield the 120 guarantee resets per banner, so patch 2 gains less under A (63.6% -> 68.1%). The experiment spends every paid pull each patch; it does not test skipping a banner to save for the next one.
- HSR soft-pity hypothesis matters most near 80 and 160 pulls: at 80 pulls 23.4% (baseline) vs 51.6% (first boost 74); at 120 pulls the gap is small (66.7% vs 70.4%). The observed data favour first boost 74 (Wasserstein 2.296 vs 9.678 pulls), so results under the baseline likely understate HSR chances.
- Endfield soft-pity start 66 vs 67 barely changes outcomes (mean first copy 77.5 vs 77.9).
- The 56.25% failsafe lowers HSR mean first copy from 104.3 to 100.0 pulls but cannot be detected in the pity data (distances unchanged, Table 3d).
- Duplicates are rare at realistic budgets: HSR expected dupes stay below 1 at every equal budget in patch 1, up to 0.901 at 240; Endfield B at 240 reaches 1.326; at income budgets the HSR baseline is at most 0.278 and every Endfield model at most 0.016. Supports ADR-003's choice to drop refunds.
- Income budgets: HSR F2P reaches 59.5% in patch 1 and 79.8% in patch 2; Endfield F2P stays under 10% (7.9%, 8.6%). Caveat: the two income figures cover different time spans (see 4.2), so this comparison needs checking before it goes in the report.
- Recommendation candidates for players **[Group decides]**: Endfield players who can reach 120 regular pulls on one banner get the character for certain; HSR players should plan for up to 180; at the sourced F2P incomes, one patch of Endfield income is far from the 80-120 pulls where Endfield chances rise (Table 3c-4 vs 3c-1).

### 4.2 Limitations (facts)
- Endfield observed pre-soft-pity rate about 1.3% (median 1.31%, pulls 1-65) vs the model's 0.8%; decision: run as is and report as a limitation (memory.md). Also visible as observed average pity 46.6 vs simulated 54.57.
- Duplicate refunds dropped: no refund currency in the engine; duplicate counts exclude pulls refunds would buy (ADR-003).
- CZN dropped; only HSR and Endfield (ADR-003).
- Tracker data are self-selected aggregates of voluntary uploads, not individual histories or the whole player base; initial pity and unfinished intervals cannot be audited (README.md; data READMEs). The Endfield source has inconsistent totals (six-star histogram 1,153 fewer than the reported six-star count) and no per-pity exposure, so the 01 Endfield observed rate is derived from the histogram (Endfield data README).
- Endfield tracker counting convention for urgent pulls is unknown; (e) is exploratory (ADR-003).
- Soft-pity sources disagree (HSR rumour 74; Endfield Talos Wiki 66 vs Game8 65), handled with variants (ADR-001).
- Endfield's 60-pull reward is really next-banner tickets; modelled as immediate urgent pulls (ADR-001 bug 9; memory.md).
- Income budgets are not on the same time base: the HSR source gives about 100 (F2P) / 125 (Express Supply Pass) limited pulls for the whole Version 4.6 period, 28 Sep - 10 Nov 2026, assuming maximum participation (uu-top.com, checked 5 Dec 2026). The Endfield source table gives per 30 days: Endfield ~17 (F2P) / ~31 (light spender with $5 monthly card); the ~21 / ~31 figures are in its table for the original Arknights, not Endfield (playerauctions.com, checked 5 Dec 2026). So Endfield F2P 21 may be the wrong game's figure, and neither Endfield number is per patch.
- Under accounting A, Endfield pulls saved from patch 1 are never spent in patch 2 (cap = new budget), so A undercounts the benefit of saving (simulations.py `play_patch`).
- 10,000 trials gives Wilson half-widths of at most about 1 percentage point on chances (Table 3c-1).

## Figures and tables to include
| File | What it shows | Where it fits |
|---|---|---|
| `results/01_pull_chance.png` | Model per-pull chance vs observed rate, both games, log scale | 3(a) |
| `results/02_first_copy_unlimited.png` | Cumulative share with a first copy, no budget limit | 3(b) |
| `results/04_budget_results.png` | Chance of the featured character vs equal budget, patches 1-2, A solid / B dashed | 3(c) |
| `results/06_pity_comparison.png` | Simulated vs observed pity histograms | 3(d) |
| `results/07_urgent_pull_comparison.png` | Endfield waiting-time CDFs, urgent pulls excluded vs included, vs tracker | 3(e) |
| `diagrams/banner_timeline_HSR.png`, `diagrams/banner_timeline_Endfield.png` | Two-patch banner timeline (carryover) | 2.3 initial conditions |
| `diagrams/pull_flowchart.png` | One pull: rate, drop, 50/50, rewards | 2.4 |
| Table 3b (`02_first_copy_unlimited.csv`) | First-copy statistics | 3(b) |
| Tables 3c-1 to 3c-4 (`04_budget_results.csv`) | Chance with CIs, all-model matrix, dupes, income budgets | 3(c) |
| Table 3d (`06_pity_comparison.csv`) | Pity distances | 3(d) |
| Table 3e (`07_urgent_pull_comparison.csv`) | Urgent counting comparison | 3(e) |
| `results/05_validation_checks.csv` (summary or appendix) | 36 checks, all PASS | 3(f) |
| Parameter tables 2.2 and 2.5 | Trials, seeds, every parameter | 2 |

## Rubric mapping
| Rubric row | Supported by |
|---|---|
| Description of mathematical approach | 1 (why each simulation), 2.4 (rate equation, featured probability, statistics), 3(d) distances |
| Model structure | 2.3 initial conditions and patch transitions, 2.4, 2.5 parameter table, model-variant table at top |
| Model implementation | 2.1 run command and reproduction, 2.2 seeds, 3(f) validation, all tables in 3 |
| Quality of writing | Section order follows the task text; one subsection per simulation (a)-(f); tables with captions naming source file and columns **[Group writes the prose]** |
| Use of technology | 2.1 (Python, numpy, matplotlib, ~40 min run, exact rerun), 2.2 (SHA-256 per-scenario seeds), figures list |

## Open points for the group
- Endfield income: confirm or replace 21 / 31 pulls per patch (source table gives Endfield ~17 / ~31 per 30 days; 21 is the original Arknights F2P figure) and decide whether to convert both games to the same time span before comparing (4.2).
- Accounting A and saved pulls: decide whether A should be allowed to spend pulls saved from patch 1, or state that A means "spend exactly the patch budget" (2.3).
- Which soft-pity variant to present as the main HSR result (data favour first boost 74), and whether to keep the baseline as the "published rules only" case.
- Whether the urgent-pull comparison (e) goes in the main results or an appendix (ADR-003 calls it exploratory).
- Wording and selection of 4.1 takeaways.
