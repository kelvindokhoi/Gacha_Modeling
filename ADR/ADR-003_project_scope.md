# ADR-003: Project scope for the final analysis

Status: Accepted. CZN and the income budgets may change later; see below.

Date: December 4, 2026

## Context

The Task 1 proposal planned three games (CZN, Endfield and HSR) and a long list of mechanics: base rates, soft and hard pity, 50/50 guarantees, milestone bonuses, duplicate refunds under two accounting versions, and community soft-pity hypotheses. It also planned three kinds of budget: equal pulls, casual F2P income, and F2P income plus a monthly pass.

While building the engine (ADR-001) and the Monte Carlo module (ADR-002), we narrowed some of this. This record states what the final analysis covers, so the report and the code agree.

## Decision

### Games

We model HSR and Arknights: Endfield. CZN is left out for now. The engine has no CZN parameters, and adding it later only needs a new parameter set in `gacha_sim.py`, because the pity, guarantee and milestone logic is shared.

### Duplicate refunds are dropped

The engine has no refund currency, and we won't add one. The proposal's `refund_impact` metric (refund currency earned, extra pulls redeemed, currency left over) is out of the analysis.

We dropped refunds for three reasons. Each game's refund and shop rules would need their own sourced tables, including how many copies trigger a refund, how much currency each gives, exchange rates and shop limits, and we don't have reliable sources for all of them. Refunds only matter after duplicates, which most budgets in our range rarely produce. And our main question is about the pulls needed for the first copy and the chance of getting it, which refunds barely touch.

The report should say that refunds were in the proposal and were cut, and that our duplicate counts don't include any pulls refunds would have bought.

### What accounting A and B mean now

In the proposal, the two accounting versions mostly existed for refunds. Version A capped every pull, free or paid, at the budget x. Version B spent x paid pulls and added any earned pulls on top.

Without refunds, the only free pulls left are Endfield's urgent ten-pulls at 30 and 60 regular pulls (ADR-001 kept both as immediate urgent pulls). So:

- For HSR, A and B always give the same result, because HSR has no free pulls.
- For Endfield, the difference is whether the 20 urgent pulls count against the budget (A) or come on top of it (B). Near the 120-pull guarantee this matters a lot. With 120 paid pulls, B always reaches pull 120 and gets the guarantee, and A stops at 100 regular pulls.

We still compute both versions. HSR can be reported once.

Accounting A enforces its cap before executing urgent pulls. If a milestone's ten-pull reward exceeds the remaining allowance, only the urgent pulls that fit are simulated. The rest are excluded from copy counts, first-copy outcomes, histories and distributions, and are not carried to the next banner. For example, a budget of 31 permits 30 regular pulls plus one urgent pull. Accounting B still executes the full reward. This fixes the previous loop, which checked the cap only after executing all ten urgent pulls and could exceed it by up to ten attempts.

### Budgets

We keep all three budget types from the proposal. Equal pulls stay as planned. The F2P and monthly-pass amounts in `pull_budget` (90 and 110 pulls per patch) are placeholders until we collect real income numbers, which we plan to do soon. Results for those two budgets shouldn't be reported until then.

### Final metrics

For each game, budget, accounting version and patch:

| Metric | Definition | Computed with (`monte_carlo_sim.py`) |
|---|---|---|
| `prob_at_least_one` | share of trials with at least one featured copy within budget, with a Wilson 95% interval | `proportion_with_confidence` |
| First-copy pulls | mean, median, 75th, 90th and 95th percentile of the pull that gives the first featured copy; once for successful runs within budget and once with no budget limit | `summarize`, `percentiles` |
| `expected_dupes` | mean of max(copies - 1, 0) over all trials | `mean_with_confidence` |
| Copy distribution | share of trials ending with 0, 1, 2, … copies | `probability_distribution` |

For the empirical comparison, we use the KS and Wasserstein distances between the simulated and observed top-rarity pity histograms. HSR uses `starrailstation_data_2026-12-04/`, and Endfield uses its own data if it covers the same thing. This is how we pick between the soft-pity variants in ADR-001.

The validation checks from ADR-001 and ADR-002 go in the report's testing section, not the main results.

## Consequences

The analysis answers the proposal's main question (how the systems change pulls needed, the chance of the featured character, and expected duplicates) for two games instead of three, and without refunds.

The proposal's "refund-impact comparisons" deliverable is gone, and the report's limitations section has to say so.

Since A and B are identical for HSR, the HSR results tables can be half as long. The Endfield comparison between A and B is now really a question about whether urgent pulls should count as part of a budget.

## Still open

### Difficulty: urgent-pull use and tracker counting

We could not verify whether TrackMyPulls includes urgent pulls in its published pity histogram. Players may save bonus pulls instead of using them immediately, so a single immediate-use assumption may not describe the uploaded histories. This is a possible source of variation, not a measured behavior in the aggregate data. The data does not identify each player's redemption timing, and whether a particular reward can be saved must be checked against the game rules.

We therefore report two Endfield waiting-time conventions in the separate `07_urgent_pull_comparison` outputs. Both start at zero pity on a fresh banner and use paired trials. The excluded version records the regular-pull wait to the first regular top-rarity drop, ignoring urgent attempts and their drops. The included version uses the engine's immediate-redemption assumption and counts every regular and urgent attempt through the first top-rarity drop of either type, in chronological order. A regular drop takes place before its milestone's urgent pulls. Urgent drops do not reset regular pity.

These are different counting conventions, not accounting A/B and not a fitted model of delayed redemption. Excluding urgent pulls is a useful comparison scenario but does not reconstruct the behavior of a player who later redeems saved pulls. The included version can exceed the regular hard-pity number in total attempts. Distances to the same tracker histogram are exploratory until its counting convention is known; a closer fit alone does not establish the website's convention. The existing Endfield simplification of immediate rewards at both 30 and 60 regular pulls still applies. Budget results and regular-pity validation remain separate.

- Real F2P and monthly-pass income for HSR and Endfield.
- Whether CZN comes back.
