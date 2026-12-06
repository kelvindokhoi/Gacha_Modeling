# Task 4: Final write-up, facts and outline

Facts and structure only. The group writes all prose. Model Description and Results reuse the Task 2 and Task 3 packs; this file gives the skeleton, the framework facts and the headline numbers.

Run settings for every result below: 10,000 trials per configuration, seed 7899, 100,000 simulated drops per model for the pity comparison (source: results/00_headline_numbers.txt; fact_sheet.md "Run settings").

---

## 1. Introduction and Background

### 1a. Describe the problem you are solving and why it is important, interesting, or relevant
What this part has to show: the problem and why it matters (task text; rubric "Quality of writing").

Problem facts (source: Monte Carlo Modeling of Gacha Systems.txt, §1.1 and §3):
- A pull = one spend of in-game currency for a chance at a character.
- Four outcomes of a pull: the featured character; a lost 50/50 (same-rarity non-featured character); a lower-rarity character; other items.
- Pity: each pull without a top-rarity drop increments a counter; soft pity raises the per-pull chance after a threshold; hard pity forces a drop; any top-rarity drop resets the counter.
- 50/50: a top-rarity drop is the featured character with probability 0.5; in HSR a loss makes the next top-rarity drop a guaranteed featured one.
- Endfield extras: one-time 120-pull first-featured guarantee per banner; urgent ten-pull at 30 regular pulls; next-banner reward at 60; featured token every 240.
- Proposal framing: a gacha pull is "not a series of independent Bernoulli trials"; several stateful mechanisms interact on every attempt (proposal §3).

Published rules used (proposal §4 game rules table):
- HSR: 0.6% base 5-star rate, 1.6% consolidated rate, 5-star guaranteed within 90 Character Event Warps, 50/50 with guarantee carry-over [4].
- Endfield: 0.8% base 6-star rate, 6-star guaranteed on pull 80, first featured within 120 pulls (does not carry over), 50% featured; 30 / 60 / 240 milestone rewards [2], [3].

Why it matters (facts the group can build the motivation on; proposal §1, §4):
- Spending decisions: players choose how many pulls/what income tier (F2P vs monthly pass) to commit; the proposal compares equal-pull, F2P and monthly-pass budgets.
- Opaque rules: the published rates do not fully specify the per-pull curve (HSR publishes base 0.6% and a 1.6% consolidated rate but no soft-pity curve [4]).
- Community rumours: HSR hidden soft pity around pulls 70–75, "6% increase every pull after pull 74", and the featured character kept in the 50/50 loss pool giving ~56.25% [7]; tested in this project as model variants.
- This is the group's original project idea (proposal §1.1).
- **[Group decides which motivation to lead with]**

Research question (verbatim, proposal §1.1):
> How do the different systems affect the distribution of pulls needed, the chance of obtaining a featured character, and the expected number of dupes?

Scope change to state (ADR-003): proposal planned CZN, Endfield, HSR; final analysis covers HSR and Endfield only. Duplicate refunds were planned and cut.

### 1b. Summarize prior important work that informs your process for solving the problem
What this part has to show: prior work and what each item contributes. Only the proposal's references [1]–[7] and the two data sources below; no other citations exist in the project files.

| Ref | Source (from proposal §8) | What it informs |
|---|---|---|
| [1] | Chaos Zero Nightmare Team, "Seasonal Combatant Rate-Up Rescue — Amplified Distress Signal: Rossweisse," CZN.gg, Oct. 21, 2026. https://czn.gg/seasonal-combatant-rate-up-rescue-amplified-distress-signal-rossweisse/ | CZN rules (1% base, +4.5% per pull from 58, hard pity 70). CZN was dropped (ADR-003); cite only if the group mentions CZN as original scope / further work. |
| [2] | GRYPHLINE, "Arknights: Endfield [Official Release Preview] DEV Comm," Jan. 17, 2026. https://endfield.gryphline.com/en-us/news/4499 | Endfield official rules: 120-pull first-featured guarantee, milestone rewards, hard pity 80, base 0.8%. |
| [3] | GRYPHLINE, "[Rejuvenation] Chartered Headhunting," Oct. 14, 2026. https://endfield.gryphline.com/en-us/news/4489 | Endfield banner rules (with [2]). |
| [4] | HoYoverse, "How does the pity system work for different banners and reruns?" HoYoverse Help Center, Sep. 23, 2025. https://support.hoyoverse.com/hc/en-us/articles/50913710696217-How-does-the-pity-system-work-for-different-banners-and-reruns | HSR official rules: 0.6% base, 1.6% consolidated, 90 hard pity, guarantee carry-over. |
| [5] | Star Rail Station, "Warp Tracker." https://starrailstation.com/en/warp | Observed HSR pity data used to test soft-pity variants. |
| [6] | "[Guide] Find out the % of getting a limited character based off how many pulls you have," Reddit r/HonkaiStarRail, Jul. 2024. https://www.reddit.com/r/HonkaiStarRail/comments/1e4px9y/guide_find_out_the_of_getting_a_limited_character/ | Prior community Monte Carlo of HSR; proposal calls it "a candidate threshold hypothesis". |
| [7] | u/kingandcg, "Can someone give me a detailed explanation on how the pity system works," Reddit r/StarRailStation. https://www.reddit.com/r/StarRailStation/comments/1f3i8na/can_someone_give_me_a_detailed_explanation_on_how/ | Hidden soft-pity rumour (boost after pull 74, +6% per pull) and the 56.25% featured-in-loss-pool rumour. |

Additional sources in the project files (not in the proposal's reference list; group decides whether to add them to the bibliography):
- Star Rail Station API snapshot, Dec 4, 2026 (`starrailstation_data_2026-12-04/README.md`): 150 character banners (146 regular + 4 collaboration); pooled file has 146 completed banners and 16,777,012 five-star results at pity 1–90. Endpoints: https://starrailstation.com/api/v1/warp_config and https://starrailstation.com/api/v1/warp_fetch/<banner_id>.
- TrackMyPulls Endfield Global Stats, Dec 4, 2026 (`trackmypulls_endfield_data_2026-12-04/README.md`): https://trackmypulls.com/en/endfield/global-stats; 1,571,612 recorded character pulls, 31,272 six-stars, 30,119 observations in the six-star pity histogram, 13 historical phases.
- Income budgets (comments on `pull_budget` in `gacha_sim.py`): HSR F2P 100 / Monthly Pass 125 per patch from https://uu-top.com/en/blog/honkai-star-rail-4-6-pull-count ; Endfield F2P 21 / Monthly Pass 31 per patch from https://www.playerauctions.com/arknights-endfield-guide/tips-guides/pity-system-guide-is-it-f2p-friendly/
- Soft-pity start sources named in ADR-001 (bug 6): Endfield Talos Wiki says first boost at 66; Game8's Endfield numbers point to 65. No URLs for these are in the project files.

---

## 2. Model Description

### 2a. Begin with a conceptual framework for your model
What this part has to show: the idea of the model before details (rubric "Description of mathematical approach", "Model structure").

- Unit simulated: one player, one banner, one pull at a time (proposal §5).
- Player state carried between pulls (ADR-001 code shape; proposal §3 variables): pity count (pulls since last top-rarity drop), guarantee flag (HSR, after a lost 50/50), regular pull number, featured copies, whether a featured win happened on a regular pull (Endfield 120 guarantee), tokens; per-banner counters reset by `new_season`.
- Per-pull chance (gacha_sim.py, `current_rate`), on pull $k$ since the last top-rarity drop:
  $$p(k) = \min\left(1,\; p_0 + \Delta \cdot \max(0,\, k - 1 - s)\right)$$
  $p_0$ = base rate, $\Delta$ = soft-pity step, $s$ = `soft_pity_start` (first boosted pull is $s+2$), forced drop at hard pity.
- Featured check on a drop (`wins_featured`): guarantee → featured; else 50/50; optional failsafe re-roll with chance $1/(1+n)$, $n$ = other top-rarity characters (7 HSR, 8 Endfield), giving 56.25% HSR / ~55.6% Endfield.
- Monte Carlo: repeat the trial 10,000 times per configuration with a scenario-specific seed (`seed_from_labels`, SHA-256 of labels); summarize with means and Wilson 95% intervals (ADR-002).
- Three-layer code structure (ADR-002):
  | Layer | File | Job |
  |---|---|---|
  | Engine | `gacha_sim.py` | how one pull works in each game |
  | Monte Carlo | `monte_carlo_sim.py` | runs trials, seeds, statistics; knows nothing about games |
  | Experiments | `simulations.py` | defines a trial: budgets, accounting A/B, patches, plots, data comparison |
- Budget types: Equal pulls (40–240), F2P income, Monthly Pass income; accounting A (urgent pulls count against the budget) vs B (urgent pulls on top) (ADR-003; fact_sheet.md).
- Suggested figure: diagrams/pull_flowchart.png (one pull, step by step).
- Suggested figures: diagrams/pity_states_HSR.png, diagrams/pity_states_Endfield.png (state diagram of pity/guarantee).

### 2b. Give a detailed description of the model
What this part has to show: equations, parameters, algorithm, testing (rubric "Model structure", "Model implementation", "Use of technology").
- Detail from Task 2 pack (parameter tables, algorithm, accounting rules, validation, development history). Do not duplicate here.
- Skeleton to follow:
  1. Parameters per game (fact_sheet.md "Engine parameters") and model variants (fact_sheet.md "Models": 8 models).
  2. The pull algorithm (pull_flowchart.png), Endfield milestones and urgent pulls.
  3. Multi-banner play (`new_season`: keeps pity, guarantee, tokens; resets per-banner counters).
  4. Budgets and accounting A/B.
  5. Monte Carlo statistics (Wilson interval, percentiles, KS and Wasserstein distances).
  6. Validation: 36 of 36 checks passed (source: results/00_headline_numbers.txt; results/05_validation_checks.csv).
- Suggested figures: diagrams/pity_states_HSR_first_boost_74.png, diagrams/banner_timeline_HSR.png, diagrams/banner_timeline_Endfield.png.

---

## 3. Results

### 3a. Results of your simulations should be included here
What this part has to show: the simulation results (rubric "Model implementation", "Use of technology").
- Detail from Task 3 pack (all tables, initial conditions, parameter values). Headline results that must appear:

1. HSR baseline, no budget limit: mean 104.3 pulls to the first featured copy (source: results/02_first_copy_unlimited.csv, HSR / 103.4, mean); median 90.0 (source: results/02_first_copy_unlimited.csv, HSR / 103.4, median); slowest 180 (source: results/02_first_copy_unlimited.csv, HSR / 103.4, slowest).
2. Endfield baseline, no budget limit: mean 77.9 pulls (source: results/02_first_copy_unlimited.csv, Endfield / 77.2, mean); slowest 120 (source: results/02_first_copy_unlimited.csv, Endfield / 77.2, slowest).
3. Equal 120 pulls, patch 1: HSR 66.7% chance of the featured character (source: results/04_budget_results.csv, HSR / Equal pulls / 120 / A / 1 / 65.7, chance_of_featured_percent); Endfield A 63.6% (source: results/04_budget_results.csv, Endfield / Equal pulls / 120 / A / 1 / 62.6, chance_of_featured_percent); Endfield B 100.0% (source: results/04_budget_results.csv, Endfield / Equal pulls / 120 / B / 1 / 78.5, chance_of_featured_percent).
4. Carry-over, 120 pulls per patch, patch 2: HSR 85.1% (source: results/04_budget_results.csv, HSR / Equal pulls / 120 / A / 2 / 0.249, chance_of_featured_percent); Endfield A 68.1% (source: results/04_budget_results.csv, Endfield / Equal pulls / 120 / A / 2 / 67.2, chance_of_featured_percent).
5. Income budgets, patch 1: HSR F2P (100/patch) 59.5% (source: results/04_budget_results.csv, HSR / F2P / 100 / A / 1 / 58.5, chance_of_featured_percent); HSR Monthly Pass (125/patch) 68.7% (source: results/04_budget_results.csv, HSR / Monthly Pass / 125 / A / 1 / 67.7, chance_of_featured_percent); Endfield F2P (21/patch) 7.9% (source: results/04_budget_results.csv, Endfield / F2P / 21 / A / 1 / 10.6, chance_of_featured_percent); Endfield Monthly Pass (31/patch), A 12.2% (source: results/04_budget_results.csv, Endfield / Monthly Pass / 31 / A / 1 / 12.8, chance_of_featured_percent) and B 15.4% (source: results/04_budget_results.csv, Endfield / Monthly Pass / 31 / B / 1 / 14.7, chance_of_featured_percent).
6. Fit to observed HSR pity data: baseline Wasserstein 9.678 pulls (source: results/06_pity_comparison.csv, HSR / none / 69.76, wasserstein_distance_pulls); first boost 74 Wasserstein 2.296 pulls, closest of the HSR variants (source: results/06_pity_comparison.csv, HSR first boost 74, wasserstein_distance_pulls); KS 0.0465 (source: results/06_pity_comparison.csv, HSR first boost 74, ks_distance). Observed average pity 60.08 (source: results/06_pity_comparison.csv, HSR first boost 74, observed_average_pity).
7. Hidden soft pity changes budget outcomes: HSR first boost 74 at 80 pulls 51.6% (source: results/04_budget_results.csv, HSR first boost 74 / Equal pulls / 80 / A / 1, chance_of_featured_percent) vs baseline 23.4% (source: results/04_budget_results.csv, HSR / Equal pulls / 80 / A / 1 / 22.6, chance_of_featured_percent).
8. Endfield fit is weaker: closest variant first boost 66, Wasserstein 7.496 pulls (source: results/06_pity_comparison.csv, Endfield first boost 66, wasserstein_distance_pulls); simulated average pity 53.82 (source: results/06_pity_comparison.csv, Endfield first boost 66, simulated_average_pity) vs observed 46.6 (source: results/06_pity_comparison.csv, Endfield first boost 66, observed_average_pity).

Expected dupes (third part of the research question), 120 pulls, patch 1: HSR 0.131 (source: results/04_budget_results.csv, HSR / Equal pulls / 120 / A / 1 / 65.7, expected_dupes); Endfield A 0.188 (source: results/04_budget_results.csv, Endfield / Equal pulls / 120 / A / 1 / 62.6, expected_dupes); Endfield B 0.306 (source: results/04_budget_results.csv, Endfield / Equal pulls / 120 / B / 1 / 78.5, expected_dupes).

Note on citation keys: the HSR and Endfield baseline rows share the `game` value with their variant rows, so an extra exact cell from the same row (e.g. a 95% bound or first_copy_mean_if_obtained) is added to the key to make the row unique for the verifier. The observed rate in results/01_pull_chance.csv is identical for every variant of a game, so those citations use a variant model name as the unique key.

### 3b. The organization should be easy to follow and it should be clear to the reader why you chose these particular simulations
What this part has to show: order of results and the reason for each, tied to the research question.

| Order | Simulation | Output file | Why chosen (tie to research question) |
|---|---|---|---|
| 1 | Validation checks | 05_validation_checks.csv | Shows the engine follows the published rules before trusting results (ADR-001, ADR-002). Could go at end of Model Description instead (ADR-003 says validation goes in the testing section). |
| 2 | Per-pull chance curve vs observed rate | 01_pull_chance.csv/.png | Shows the rule each game applies on each pull; the base of "distribution of pulls needed". |
| 3 | First copy, no budget limit | 02_first_copy_unlimited.csv/.png, 03_first_copy_distribution.csv | Directly answers "distribution of pulls needed" (mean, median, p90). |
| 4 | Equal-pull budgets 40–240, A and B, patch 1 | 04_budget_results.csv/.png | Same budget for both games isolates the effect of the systems on "chance of obtaining a featured character" and "expected number of dupes". |
| 5 | Two patches with carry-over | 04_budget_results.csv (patch 2 rows) | Pity and guarantee carry over (proposal §3); shows what saving/continuing buys. |
| 6 | Income budgets F2P / Monthly Pass | 04_budget_results.csv (F2P, Monthly Pass rows) | Realistic per-patch income; ties results to the spending decision. |
| 7 | Rule variants vs observed tracker data | 06_pity_comparison.csv/.png | Tests the community rumours [7] against Star Rail Station [5] and TrackMyPulls data. |
| 8 | Endfield urgent-pull counting (exploratory) | 07_urgent_pull_comparison.csv/.png, 07_urgent_pull_distributions.csv | Tracker convention unknown; two conventions reported (ADR-003 "Still open"). |

- **[Group decides final order]**; the table follows the order in results/00_headline_numbers.txt.

---

## 4. Conclusions

### 4a. What solutions do you offer to the problem you are given?
What this part has to show: answers to the research question and player-facing takeaways. **[Group decides wording and which to keep]**

Candidate takeaways (each backed by a fact in §3a):
- Pulls needed: Endfield's first copy comes sooner on average than HSR's (77.9 vs 104.3 mean; §3a items 1–2) and is capped at 120 regular pulls vs 180 for HSR.
- Chance within a budget: at equal 120 pulls HSR and Endfield-A are similar (66.7% vs 63.6%); Endfield-B reaches 100% because urgent pulls carry the player to the 120 guarantee (ADR-003).
- Whether urgent pulls count against the budget (A vs B) is the main Endfield difference at 80–120 pulls (§3a item 3).
- Carry-over raises HSR's chance from 66.7% to 85.1% over two 120-pull patches (§3a item 4).
- At the sourced income levels, an HSR F2P player has 59.5% for one featured character per patch; an Endfield F2P player 7.9% (§3a item 5) — subject to the comparability limitation below.
- HSR observed pity data fits a hidden soft pity starting at pull 74 much better than the published-only model (Wasserstein 2.296 vs 9.678; §3a item 6); this supports the community rumour [7]. The 56.25% failsafe variant barely changes the fit (Wasserstein 9.646 vs 9.678; source: results/06_pity_comparison.csv, HSR 56.25% featured, wasserstein_distance_pulls).
- Expected dupes are small at 120 pulls (0.131 HSR, 0.188 / 0.306 Endfield A / B; §3a).

### 4b. What are the limitations of the work you did?
What this part has to show: honest limits (rubric "Description of mathematical approach").
- Endfield observed per-pull rate before soft pity is about 1.3% vs the model's 0.8% (memory.md decision; e.g. pull 1 observed 1.414% (source: results/01_pull_chance.csv, Endfield 55.6% featured / 1, observed_chance_percent); pull 30 observed 1.271% (source: results/01_pull_chance.csv, Endfield 55.6% featured / 30, observed_chance_percent); mean over pulls 1–65 = 1.34%, computed from the same CSV). Run as is, reported as a limitation. Likely why simulated Endfield average pity (53.82–54.57) exceeds observed 46.6.
- HSR observed pre-soft-pity rate is also above 0.6% (pull 1 observed 0.732% (source: results/01_pull_chance.csv, HSR 56.25% featured / 1, observed_chance_percent); mean over pulls 1–73 = 0.70%, computed). **[Group decides whether to mention]**
- Duplicate refunds dropped (ADR-003): dupe counts exclude pulls refunds would have bought; proposal's `refund_impact` deliverable is gone.
- CZN dropped (ADR-003); research question answered for two games, not three.
- Tracker data are self-selected aggregates of voluntary uploads, not individual histories or the full player population; initial pity and unfinished intervals cannot be audited (both data READMEs). Distances reported, not p-values, for this reason (ADR-002).
- Endfield data: urgent-pull counting convention of TrackMyPulls unknown; six-star histogram has 1,153 fewer entries than the reported six-star count; no per-pity exposure, so no observed hazard; `fiftyFifty` is null (trackmypulls README). Urgent-pull comparison is exploratory (07_* files).
- Endfield soft-pity start disagrees between sources: Talos Wiki first boost 66, Game8 numbers point to 65 (= first boost 67 in code) (ADR-001 bug 6). Both run; neither fits well.
- Both Endfield 30 and 60 rewards are modelled as immediate urgent ten-pulls, though the 60 reward is really ten tickets for the next banner (ADR-001 bug 9; memory.md).
- Forced 120th Endfield drop assumed to reset pity (ADR-001 open question; not confirmed in-game).
- Income budgets each come from a single web source (gacha_sim.py comments). Endfield 21/31 vs HSR 100/125 pulls per patch may not cover comparable patch lengths (proposal §2.1 notes patch length differs per game). ADR-003 still lists real income numbers as open and calls the old 90/110 values placeholders; the code now uses the sourced 100/125 and 21/31 (commit 5832567 "update pull budget with source").
- Model assumes every player starts at zero pity with no guarantee (proposal §2.3) and spends immediately.
- 10,000 trials per configuration: 95% chance intervals about ±1 percentage point (e.g. HSR 120 pulls: 65.7–67.6%).

### 4c. What further work could be done to enhance the model?
What this part has to show: concrete next steps.
- Add CZN: only a new parameter set in `gacha_sim.py` is needed; rules in [1] (ADR-003).
- Add duplicate refunds with sourced refund/shop tables and accounting B feedback loop (proposal §3; ADR-003).
- Fit the hidden soft-pity curve (start and step) to the data instead of testing three start values; also fit Endfield's base rate given the ~1.3% observed.
- Per-banner data comparison (both datasets have per-banner/phase files; regular vs collaboration HSR banners) instead of pooled histograms.
- Real income ledgers (daily/weekly/event income per patch) instead of single-source totals; normalize by patch length.
- Model delayed urgent-pull redemption / next-banner tickets for the Endfield 60 reward.
- Verify TrackMyPulls counting convention before using 07 comparison as evidence.
- More trials (proposal: "increase if our laptop survives") to narrow intervals.
- Proposal's planned Jupyter Notebook deliverable (proposal §6.1) vs actual Python scripts: **[Group decides whether to mention]**.

---

## 5. Cross-reference: what Task 4 reuses from Tasks 2 and 3

| Task 4 section | Reuses from Task 2 pack | Reuses from Task 3 pack | New in Task 4 |
|---|---|---|---|
| 1a Problem and relevance | Problem statement only if Task 2 has one | — | Motivation, research question, scope change |
| 1b Prior work | — | — | Reference table [1]–[7], data sources |
| 2a Conceptual framework | Conceptual summary, three-layer structure, pull_flowchart | — | Short condensed version |
| 2b Detailed model | Equations, parameter tables, algorithm, accounting, validation, development process | Parameter/initial-condition tables (for reproducibility) | — |
| 3a Results | — | All results tables and figures, headline numbers | Selection of 5–8 headline results |
| 3b Organization/justification | — | Intro paragraph listing simulations and why | Ordering table tied to research question |
| 4a Solutions | — | Task 3 "conclude or recommend" | Final takeaways |
| 4b Limitations | Challenges / adjustments (ADR-001, ADR-003) | Any limitations noted | Consolidated list |
| 4c Further work | — | — | Further-work list |

---

## Figures and tables to include

| File | What it shows | Where it fits |
|---|---|---|
| diagrams/pull_flowchart.png | Steps of one pull | 2a |
| diagrams/pity_states_HSR.png | HSR pity/guarantee states | 2a |
| diagrams/pity_states_Endfield.png | Endfield pity states, 120 guarantee, milestones | 2a |
| diagrams/pity_states_HSR_first_boost_74.png | HSR with hidden soft pity at 74 | 2b |
| diagrams/banner_timeline_HSR.png, diagrams/banner_timeline_Endfield.png | Multi-banner carry-over | 2b |
| results/05_validation_checks.csv | 36/36 checks passed | 2b or 3 (group decides) |
| results/01_pull_chance.png (+ .csv) | Model per-pull chance vs observed rate | 3; also 4b (Endfield 1.3% vs 0.8%) |
| results/02_first_copy_unlimited.png (+ .csv) | Cumulative share with first copy, no budget | 3 |
| results/03_first_copy_distribution.csv | Share of first copies on each pull | 3 (appendix) |
| results/04_budget_results.png (+ .csv) | Chance, dupes by budget, accounting, patch | 3 |
| results/06_pity_comparison.png (+ .csv) | Simulated vs observed pity, KS/Wasserstein | 3; 4a |
| results/07_urgent_pull_comparison.png (+ .csv), results/07_urgent_pull_distributions.csv | Endfield urgent-pull conventions (exploratory) | 3 (end) or 4b |
| Table: references [1]–[7] + data sources | Prior work | 1b |
| Table: three-layer code structure | Model structure | 2a |

## Rubric mapping

| Rubric row | Supported by |
|---|---|
| Description of mathematical approach | 1a (stateful pulls, not Bernoulli), 2a (rate equation, Monte Carlo, Wilson intervals), 4b |
| Model structure | 2a (state, three layers, figures), 2b (Task 2 pack) |
| Model implementation | 2b (validation 36/36), 3a, 3b |
| Quality of writing | 3b ordering table, cross-reference table §5; prose by the group |
| Use of technology | 2a three-layer Python code, seeded SHA-256 scenario seeds, API data downloads (1b), 3a figures |

## Open points for the group
- Which motivation to lead with in 1a; whether to cite CZN [1] at all.
- Whether to add the two tracker datasets and the two income-budget web pages to the formal reference list (not in the proposal's list).
- Where validation goes (end of Model Description vs start of Results).
- Which candidate takeaways in 4a to keep, and wording.
- ADR-003 still says the income budgets are placeholders (90/110); code has sourced 100/125 and 21/31. Confirm the ADR is stale before reporting income results.
- No URL in the project files for the Talos Wiki or Game8 soft-pity claims.
