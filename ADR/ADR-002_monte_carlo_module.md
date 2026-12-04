# ADR-002: A Monte Carlo module that only does the math

Status: Accepted. `monte_carlo_sim.py` is written and tested, and not committed yet.

Date: December 4, 2026

## Context

The project has three layers:

| File | Job |
|---|---|
| `gacha_sim.py` | Game engine: how one pull works in each game (ADR-001) |
| `monte_carlo_sim.py` | Monte Carlo math: running trials and turning results into numbers |
| `simulations.py` | Experiments: what one trial is, budgets, accounting, patches, plots |

An earlier attempt, `monte_carlo_simulation.py`, mixed all three. It had its own copy of the game rules, its own budget loop and its own experiment matrix, so the same pull logic existed in two places, and a fix in one didn't reach the other. We reverted it in `f59e10b`. This ADR sets the rules for the Monte Carlo layer so that doesn't happen again.

## Decision

`monte_carlo_sim.py` knows nothing about gacha games. It never imports `gacha_sim`, and it has no pity, banners, budgets or accounting rules. It takes a trial function, runs it, and summarizes whatever numbers come back. It also doesn't write files or draw plots. Those belong to `simulations.py`.

### Running trials

`run_trials(trial_function, trial_count, seed)` seeds Python's global `random` and calls the trial function `trial_count` times. We seed the global generator, not a private one, because `GachaSystem.pull_helper` calls `random.random()` directly. Seeding anything else would leave the engine unseeded.

`seed_from_labels(base_seed, *labels)` turns a base seed and a scenario description, such as `("HSR", 90, "A")`, into a seed through SHA-256. Each scenario then gets its own repeatable stream of random numbers, and adding a new scenario doesn't shift the results of the old ones. Python's built-in `hash` wasn't an option, because it changes between runs for strings.

### Statistics

| Function | Returns | Why we need it |
|---|---|---|
| `mean_with_confidence` | mean, standard error, 95% interval | average pulls to the first copy, average duplicates |
| `proportion_with_confidence` | proportion with a Wilson 95% interval | chance of getting the featured character within a budget |
| `percentiles`, `summarize` | median, p75, p90, p95, plus count, standard deviation, min, max | "90% of players have it by pull N" |
| `histogram`, `probability_distribution`, `cumulative_distribution` | counts, probabilities, cumulative share | distribution tables and plots |
| `chance_at_most` | share of values at or below a threshold | "% within 90 pulls" |
| `running_mean` | the mean after each trial | checking that the trial count is large enough |
| `trials_needed_for_proportion`, `trials_needed_for_mean` | trials for a target margin | choosing the trial count |

We used the Wilson interval instead of the usual `p ± 1.96·sqrt(p(1-p)/n)`. Some budgets give success chances near 0% or 100%, where the usual interval can go below 0 or collapse to zero width. Wilson stays inside [0, 1] and still has a real width at 0 successes.

The mean interval is the normal approximation. With 10,000 trials, that's accurate even for skewed waiting times.

### Comparing distributions

`kolmogorov_smirnov_distance` and `wasserstein_distance` compare two count histograms of the form `{value: count}`. They take histograms instead of raw lists because the observed HSR data in `starrailstation_data_2026-12-04/` is aggregate counts at each pity value, not individual pull records. Simulated results go through `histogram` first, so both sides use the same format, and the totals don't have to match.

The KS distance is the largest gap between the two cumulative curves. The Wasserstein distance is the area between them, measured in pulls, so "the model is off by about 1.3 pulls" can be read straight from it. We report distances, not p-values. With millions of tracker records, every p-value would be tiny, and the tracker data is self-selected, so a formal test would claim more than the data supports.

## How we tested it

| Check | Result |
|---|---|
| Same seed twice | identical trials |
| Same labels twice, different labels | same seed; different seed |
| 40,000 trials, 2% chance, 50 pulls | Wilson interval 0.6299–0.6393 contains the exact 0.6358 |
| 0 successes in 100 | interval 0 to 0.037, inside [0, 1] and not zero-width |
| 2,000 samples of 200 from a known mean | the 95% interval covered the true mean 94.4% of the time |
| Summary of 1 to 10 | mean 5.5, median 5.5, min 1, max 10, standard deviation matches the formula |
| Histogram, probability and cumulative functions | match hand-computed values; probabilities sum to 1, cumulative ends at 1 |
| KS distance | 0 for histograms with the same shape, 1 for histograms with no overlap |
| Wasserstein distance | 1 for a shift of one pull, 10 for a shift of ten |
| Trials needed for ±1% at p = 0.5 | 9,604, matching the textbook formula |

As a last check we ran the fixed engine through it: 10,000 HSR first-copy trials gave a mean of 104.0 pulls (95% interval 103.0–105.0), a median of 90, a maximum of 180, and 55.5% within 90 pulls.

## Consequences

The pull rules live only in `gacha_sim.py`, so fixing the engine fixes every experiment at once.

`simulations.py` has to define what one trial is: which engine, how many pulls, which accounting rule, and when to call `new_season`. That makes it the longest of the three files, but all the experiment design is in one place.

Because `monte_carlo_sim.py` has no game logic, it can be tested on problems with known answers, and we did. If a result looks wrong later, the cause is in the engine or the experiment, not in the statistics.

We lose the check we had before, where two separately written engines had to agree. The tests above against known answers replace it.

## Alternatives considered

**Keeping the budget and accounting loop in the Monte Carlo module.** A generic "spend x pulls on an engine" helper would save a few lines in `simulations.py`. We didn't do it because the accounting rules (A caps every pull, B adds free pulls on top) are part of our experiment, not Monte Carlo math, and putting them here would make this module depend on how the engine works.

**Using SciPy for the statistics.** SciPy has Wilson intervals, KS and Wasserstein. We only need a few short formulas, and writing them out keeps the math visible for the Task 2 write-up. SciPy's KS also expects raw samples, not count histograms.

**Each trial getting its own generator.** Passing a `random.Random` object into every trial is cleaner, but the engine would have to change to accept it. We kept the engine as it is and seed the global generator instead.
