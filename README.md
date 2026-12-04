# Monte Carlo modeling of gacha systems

MTH305 Project 4. We simulate limited character banners in Honkai: Star Rail (HSR) and Arknights: Endfield to see how pity, the 50/50, guarantees, milestone rewards and duplicate refunds change how many pulls a featured character takes, how often a budget is enough, and how many duplicates come out of it. The full plan is in `Monte Carlo Modeling of Gacha Systems.txt`.

## Files

| File | What it is |
|---|---|
| `Monte Carlo Modeling of Gacha Systems.txt` | The Task 1 proposal. This is the spec the code follows. |
| `gacha_sim.py` | Our pull engine (`GachaSystem`) with HSR and Endfield parameters, with the ADR-001 fixes applied. |
| `ADR-001_gacha_sim_fixes.md` | The decision record for the `gacha_sim.py` fixes: what was wrong, the replacement code, what the first run showed, and what's still open. |
| `monte_carlo_simulation.py` | The full simulation module: game rules, the pull loop, budgets, accounting A and B, two-patch carryover, summary statistics and the experiment matrix. |
| `task2_model_data.py` | The Task 2 script. Runs `GachaSystem` from `gacha_sim.py` through trials, budgets, accounting A and B and two patches, and writes the tables and plots in `task2_results/`. |
| `task2_results/` | The first full run: 10,000 trials per configuration. Start with `00_headline_numbers.txt`. |

## Running it

You need Python 3.10 or newer, NumPy and matplotlib.

```powershell
python -m pip install numpy matplotlib
python task2_model_data.py
python monte_carlo_simulation.py --trials 10000 --output results
```

The full matrix takes about 10 to 15 minutes at 10,000 trials per configuration. Use `--trials 200` for a quick check. Other options are `--seed` (default 6767 plus the character codes of "HUSS! HUSS! HUSS!") and `--patches` (default 2).

The run writes two files:

- `results/summary.csv` has one row per game model, budget scenario, accounting version and patch.
- `results/run_config.json` has the seed, the trial count, the budgets and every rule setting, so a run can be repeated exactly.

You can also call the simulations directly:

```python
import random
import monte_carlo_simulation as simulation

patch_results = simulation.simulate_hsr(90, "B", random.Random(2026))
patch_results[0].featured_copies
patch_results[1].first_copy_pull
```

`simulate_endfield` works the same way. For the HSR hypotheses, pass `rules=simulation.HSR_SOFT_PITY_HYPOTHESIS` or `rules=simulation.HSR_FEATURED_IN_LOSS_POOL_HYPOTHESIS`. The module also has `CZN_RULES` from the original proposal, but our current scope is HSR and Endfield.

## What the model does

Each trial is one player pulling one pull at a time. On every pull the model works out the top-rarity chance from the current pity, draws a random number, decides whether the drop is the featured character, updates pity and the guarantee, then claims any milestone reward.

The top-rarity chance on the n-th pull since the last top-rarity drop is

```
chance(n) = 1                                         if n >= hard pity
chance(n) = base rate + step * (n - soft start + 1)   if n >= soft start
chance(n) = base rate                                 otherwise
```

capped at 1. The soft-pity threshold pull gets the first increment.

HSR uses a 0.6% base rate and hard pity at 90. A top-rarity drop is featured with probability 0.5, and losing the 50/50 guarantees the featured character on the next top-rarity drop. Pity and the guarantee carry into the next banner. The baseline has no soft pity, because HoYoverse doesn't publish one, so it won't reproduce the published 1.6% consolidated rate.

We test two community hypotheses for HSR as separate models. One adds 6% per pull starting at pull 74. The other puts the featured character back into the losing pool, which raises the featured chance to 0.5 + 0.5/8 = 56.25%. Neither is a confirmed mechanic.

Endfield uses a 0.8% base rate, +5% per pull from pull 66, and hard pity at 80. There is a 50/50 with no guarantee after a loss. If the featured character hasn't come from a regular pull by pull 120 of a banner, pull 120 gives it. Regular pity carries over, but the 120 guarantee and the milestone counters reset each banner. Milestones are counted on regular pulls in the current banner:

- At 30 pulls, the player gets 10 urgent pulls. They use the base rate, don't touch pity, and don't count toward milestones or the 120 guarantee.
- At 60 pulls, the player gets 10 tickets for the next banner. They expire if the next banner doesn't use them.
- Every 240 pulls, the player gets a potential token. It is counted separately from featured copies and can't stand in for a missing character.

### Budgets and accounting

Version A caps every attempt, free or paid, at the budget x. Free pulls are used first, so they save paid pulls, and the saved pulls carry into Patch 2. Patch 2 still caps attempts at x. Version B spends x paid pulls and then every free pull earned on top.

The budget scenarios are equal pulls (40, 80, 120, 160, 200 and 240 per patch) and two income tiers per patch. The income tiers are placeholders: 90 pulls for F2P and 110 with the monthly pass, the same numbers as in `gacha_sim.py`. They need to be replaced with real income ledgers before we report income results.

### Refunds

Refunds are off by default. A sensitivity run uses an illustrative table: 0 for a first copy, 5 for copies 2 to 6, and 20 after that, with 20 currency per pull and at most 10 exchanges per banner. These numbers are made up to test the feedback loop. They are not either game's shop rules.

Only top-rarity characters are modeled. Lower rarities, items and their refunds are left out. The off-banner pool is 7 placeholder characters for HSR and 8 for Endfield, all equally likely. Owned copies carry across patches, but last patch's featured character isn't added to the next off-banner pool.

### Outputs

For each configuration and patch, `summary.csv` reports:

- `prob_at_least_one` with a Wilson 95% interval
- the mean, median, 75th, 90th and 95th percentile of the first-copy pull, for runs that got the character within budget and for runs continued until the first copy ("uncensored")
- `expected_featured_copies`, `expected_dupes` (mean of copies minus one, floored at zero) and `copy_distribution`
- average pulls made, paid pulls spent and left over, urgent pulls used, tickets used and carried, tokens, refund currency earned, refund pulls redeemed and refund currency left

`compare_with_observed_intervals` compares the model with real HSR records. It takes the gaps between consecutive top-rarity drops (1 to 90) and returns the KS distance and the Wasserstein distance in pulls. Leave out the first gap if its starting pity is unknown, and any unfinished gap. Save the source URL, export date and any filtering along with the data. We haven't collected the data yet.

## Validation

These checks were run against `monte_carlo_simulation.py`:

| Check | Result |
|---|---|
| No pity, p = 0.02, 50 pulls | 0.6377 simulated vs 0.6358 from 1 - (1 - p)^50 |
| Longest gap between top-rarity drops | never past hard pity (90 for HSR, 80 for Endfield) |
| Longest wait for the first featured copy | 180 for HSR (two hard pities), 130 for Endfield (120 regular + 10 urgent) |
| 56.25% hypothesis | 0.5629 |
| Accounting A vs B, Endfield, 100 pulls | A makes exactly 100 attempts and carries 10 paid pulls; B makes 110 |
| Refund exchange | stops at the exchange limit, and the currency adds up |

## Status

- The ADR-001 fixes are in `gacha_sim.py`.
- `task2_model_data.py` has run at 10,000 trials, and all 25 checks in `task2_results/05_validation_checks.csv` passed. To rerun it, use `python task2_model_data.py` (15 to 20 minutes, or `--trials 1000` for a quick pass).
- First-copy pulls count every attempt, including Endfield's urgent pulls. Regular-pull numbers are in separate columns.
- The income ledgers and the refund tables are placeholders, so the income rows in the results aren't real yet.
- The comparison with public HSR records is waiting on data.

## Sources

The proposal is the main spec. These pages back up specific rules:

- HoYoverse Help Center, HSR pity: https://support.hoyoverse.com/hc/en-us/articles/50913710696217-How-does-the-pity-system-work-for-different-banners-and-reruns. Base and consolidated rates, and hard pity. It says nothing about the soft-pity or 56.25% hypotheses.
- Endfield notice 4499: https://endfield.gryphline.com/en-us/news/4499. Urgent pulls use base rates and are separate from the first-featured guarantee.
- Endfield notice 4489: https://endfield.gryphline.com/en-us/news/4489. The 60-pull dossier becomes 10 tickets for the next banner and expires, and the 240-pull token.
- Endfield Talos Wiki, Headhunting: https://endfield.wiki.gg/wiki/Headhunting. The +5% per pull after 65 pulls, and pity resetting on any 6-star drop. This is a community wiki, not an official page. Game8 gives 75.8% on pull 79, which would mean the boost starts on pull 65, so the sources disagree by one pull. The official in-game banner details should settle it.
