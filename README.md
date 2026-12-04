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
| `starrailstation_data_2026-12-04/` | Public HSR warp statistics collected on December 4, 2026. Regular and collaboration character banners are grouped in `character_banners/`. |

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

`compare_with_observed_intervals` compares the model with real HSR records. It takes the gaps between consecutive top-rarity drops (1 to 90) and returns the KS distance and the Wasserstein distance in pulls. Leave out the first gap if its starting pity is unknown, and any unfinished gap. Save the source URL, export date and any filtering along with the data. The Star Rail Station dataset below contains aggregate histograms, so it needs a weighted histogram comparison rather than being passed directly to this interval-list function.

## Retrieving the observed HSR data

We collected a snapshot of the public [Star Rail Station warp tracker](https://starrailstation.com/en/warp#char_event) on December 4, 2026. We inspected the site's requests and frontend code, then tested its public JSON endpoints without a login or cookies. The api-anything discovery step found the configuration request but could not save an operation because the page's language parameter was not used by the API. The download uses Python's standard library to call the verified endpoints directly.

1. Fetch [warp_config](https://starrailstation.com/api/v1/warp_config), which lists banner IDs, featured item IDs, start/end timestamps, and companion banners.
2. For every configured banner ID, fetch `https://starrailstation.com/api/v1/warp_fetch/<banner_id>`. For example, [banner 2003](https://starrailstation.com/api/v1/warp_fetch/2003) returns the original Seele banner's statistics. We tested both this banner and the original Acheron banner (`2025`). The optional `compare_id` parameter is omitted; testing confirmed that omitting it preserved the five-star distribution.
3. Save each response unchanged, with its source URL, UTC retrieval time, HTTP status, and SHA-256 hash in `manifest.json`. Requests are sequential, with a 0.35-second pause after each attempt. The downloader stops on authentication, access-denied, or rate-limit responses.
4. Build per-banner tables and a pooled completed-character distribution from the saved responses. Banner status is determined using the configuration response's timestamp. No additional API requests are needed to rebuild the tables.

To resume the download or regenerate the derived files, run this from the repository root:

```powershell
python starrailstation_data_2026-12-04/download.py
```

No extra Python packages are required. Existing configuration and downloaded responses are reused. To collect a new snapshot, copy `download.py` into a new dated folder and run that copy; this keeps the original snapshot intact.

### Character banner group

The download contains all 302 configured banners. Our comparison group is `starrailstation_data_2026-12-04/character_banners/`, which holds **146 regular character banners and 4 collaboration character banners together**. The other 152 banners are stored in `other_banners/` and do not enter the character comparison. Category labels are inferred from banner ID families: `2xxx` for regular characters and `5xxx` for collaboration characters.

| File inside `character_banners/` | Contents |
|---|---|
| `raw/banner_<id>.json` | Complete API response for each character banner. |
| `banners.jsonl` | Banner metadata, category, completion status, and summary statistics. |
| `pity_distributions.jsonl` | Per-banner counts and reported rates at each pity value. |
| `daily_pulls.jsonl` | Pull totals indexed by banner day. |
| `completed_character_distribution.json` | Combined five-star pity histogram, normalized probability, CDF, and observed hazard for completed regular and collaboration character banners. |

The pooled file includes 146 completed banners (142 regular and all 4 collaboration banners), with **16,777,012 five-star results at pity 1–90**. The 4 active regular character banners remain in the per-banner files but are excluded from the pool. Another 63,012 five-star observations outside 1–90 are preserved in the source data and recorded separately in the pooled file, rather than included in the normalized distribution.

The API's `stats.by_rollnum_pulls_5` supplies the five-star counts, `by_rollnum_pulls_all` supplies pull exposure at each five-star pity, and `by_rollnum_chance_5` supplies the site's reported rates. The pooled probability is the count at a pity divided by the total included five-star count; the observed hazard is the count divided by pull exposure at that pity. Compare probability/CDF with simulated waiting times for **any five-star**, and hazard with the model's per-pull chance curve. Neither directly measures the wait for a featured character or success within a budget.

All 302 responses contained statistics, all 303 raw-file hashes (including configuration) were checked, and every banner's five-star histogram summed to its reported five-star total. The pooled probabilities sum to 1 and the final CDF is 1. Coverage and source-total checks are recorded in `validation.json`; the [dataset README](starrailstation_data_2026-12-04/README.md) describes the fields and filtering in more detail.

These are aggregates of voluntary tracker uploads for past banners, retrieved at the snapshot date. They are not historical snapshots of what the site reported on each past date, individual player histories, or the complete HSR player population. Initial pity and unfinished intervals cannot be audited from these aggregates, and users can appear in multiple banners. Keep the category labels when testing whether regular and collaboration banners follow the same mechanics.

## Retrieving the observed Endfield data

The [TrackMyPulls Endfield Global Stats](https://trackmypulls.com/en/endfield/global-stats) snapshot is saved in `trackmypulls_endfield_data_2026-12-04/`. Its tested public endpoint is [global-stats.txt](https://trackmypulls.com/en/endfield/global-stats.txt): a Next.js text response containing a `globalStats` JSON object, rather than a standalone JSON API. We retrieved it without authentication or cookies and checked that the extracted object matched the one embedded in the HTML page.

```powershell
python trackmypulls_endfield_data_2026-12-04/download.py
```

The standard-library script saves the original response, extracted JSON, URL, UTC retrieval time, and SHA-256 hash. Rerunning it verifies and reuses the saved response, then rebuilds the tables. Copy the script into a new dated folder to collect a fresh snapshot.

`character_banners/` groups Chartered Headhunting data: the all-time aggregate and all 13 returned historical phases. Arsenal and standard data are isolated in `other_banners/`. The source was updated December 3, 2026; its last returned phase ends November 26. It reports 1,571,612 recorded character pulls and 31,272 six-stars, with 30,119 observations in the six-star pity histogram. `character_banners/six_star_distribution.json` contains the recorded histogram, normalized probabilities, and CDF at pity 1–80. The displayed estimate of 3,154,435 character pulls is kept separately and is not treated as observed data.

The source totals do not fully reconcile: the all-time six-star count exceeds its histogram by 1,153, and summed phase pulls exceed the all-time character total by 3,214. Per-pity exposure is absent and `fiftyFifty` is null. Free/urgent-pull and guarantee handling still needs verification before using these aggregates to validate the model. See the [Endfield dataset README](trackmypulls_endfield_data_2026-12-04/README.md) and `validation.json` for the complete retrieval method, fields, and discrepancies.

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
- Public HSR banner aggregates have been collected in `starrailstation_data_2026-12-04/`. The simulation comparison still needs to be run using the character-banner histograms.

## Sources

The proposal is the main spec. These pages back up specific rules:

- HoYoverse Help Center, HSR pity: https://support.hoyoverse.com/hc/en-us/articles/50913710696217-How-does-the-pity-system-work-for-different-banners-and-reruns. Base and consolidated rates, and hard pity. It says nothing about the soft-pity or 56.25% hypotheses.
- Endfield notice 4499: https://endfield.gryphline.com/en-us/news/4499. Urgent pulls use base rates and are separate from the first-featured guarantee.
- Endfield notice 4489: https://endfield.gryphline.com/en-us/news/4489. The 60-pull dossier becomes 10 tickets for the next banner and expires, and the 240-pull token.
- Endfield Talos Wiki, Headhunting: https://endfield.wiki.gg/wiki/Headhunting. The +5% per pull after 65 pulls, and pity resetting on any 6-star drop. This is a community wiki, not an official page. Game8 gives 75.8% on pull 79, which would mean the boost starts on pull 65, so the sources disagree by one pull. The official in-game banner details should settle it.
