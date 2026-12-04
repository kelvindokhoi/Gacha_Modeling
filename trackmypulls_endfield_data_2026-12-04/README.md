# TrackMyPulls Endfield statistics

Collected December 4, 2026 from [Endfield Global Stats](https://trackmypulls.com/en/endfield/global-stats). The source reports `updatedAt: 2026-12-03T09:57:55.003Z`.

## Retrieval

The tested public endpoint is **GET https://trackmypulls.com/en/endfield/global-stats.txt**. It returned HTTP 200 without authentication or cookies, using `User-Agent: Mozilla/5.0`. This is a Next.js React Server Components response with `text/plain` content, not a documented standalone JSON API. Its `globalStats` property contains a complete JSON object; `download.py` uses the JSON decoder to extract that object without executing JavaScript. The extracted object was also compared with the `globalStats` object embedded in the HTML page and matched exactly.

api-anything did not produce a saved operation: its learner required a changing parameter and did not find a matching statistics request for the language parameter. Direct inspection of the public HTML, frontend bundle, and text response established the working read endpoint. Nothing was published to the shared catalog.

Run from the repository root:

```powershell
python trackmypulls_endfield_data_2026-12-04/download.py
```

The script uses only Python's standard library. It reuses and hash-checks an existing snapshot and regenerates derived files. To obtain a fresh snapshot, copy the script into a new dated folder and run that copy. A missing expected JSON object causes an error rather than silently extracting a different object.

## Files

| File | Contents |
|---|---|
| `raw/global-stats.txt` | Unmodified HTTP response containing all public statistics returned for Endfield. |
| `raw/global_stats.json` | Complete extracted JSON, including estimates and methodology. |
| `manifest.json` | URL, retrieval time, response type, HTTP status, and SHA-256 hash. |
| `character_banners/all_time.json` | All-time `special` (Chartered Headhunting) statistics. |
| `character_banners/phases.json` | All 13 returned historical character phases, with dates, featured metadata, item counts, estimates, and histograms. These are phase groups, not necessarily individual banners. |
| `character_banners/pity_distributions.jsonl` | Five-star and six-star histogram bins for all-time and each phase; probability and CDF normalized using each histogram's own sum. |
| `character_banners/six_star_distribution.json` | All-time six-star histogram at pity 1–80, ready for a weighted waiting-time comparison. |
| `other_banners/` | Arsenal and standard statistics, excluded from the character comparison. |
| `validation.json` | Recorded/estimated totals, histogram checks, and unresolved discrepancies. |

## What the source contains

- Character all-time total: **1,571,612 recorded pulls**, with **31,272 reported six-star results**.
- All-time six-star pity histogram: **30,119 observations**, 80 bins. Bin index zero represents pity 1, as in the site's chart.
- Character estimate: **3,154,435 pulls**. The frontend prefers estimated totals for display; estimates are preserved but never used as recorded histogram observations here.
- Historical phases: **13**, from version 1.0 phase 1 through version 1.6 phase 2. The latest phase ends November 26, 2026. No later phase is present in this response despite the December update timestamp.
- `topItems` provides counts and shares by character. Phase `featured` identifies featured characters, but its `count` can reflect an estimated count; use recorded `stats.topItems` when analyzing recorded counts.
- `fiftyFifty` is null for all returned banner types. There is no explicit per-pull win/loss or guarantee history.

## Comparison limits and source discrepancies

The model now exports two exploratory Endfield comparison variants in `results/07_urgent_pull_comparison.csv` and the matching plot: urgent pulls excluded (regular-pull waiting time) and urgent pulls included with immediate use (total-attempt waiting time). Their full distributions are in `07_urgent_pull_distributions.csv`. The tracker data is unchanged. Player timing may vary if bonus pulls are saved, but these aggregates cannot establish that behavior or the site's counting convention. See ADR-003 for the modeling difficulty and the precise definitions; neither variant is confirmed as the site's method.

The six-star histogram has **1,153 fewer entries** than the reported six-star count. Phase recorded pulls sum to **1,574,826**, which is **3,214 more** than the all-time character total. Phase six-star histograms sum to **30,091**, which is **28 fewer** than the all-time histogram. All values are preserved; the cause is not established. Do not add the all-time histogram to the phase histograms or assume phases form an exact partition.

The source provides no per-pity exposure denominator, so these files do not calculate an observed per-pull hazard. Compare the normalized histogram/CDF with the simulated waiting time to any six-star, not the first featured copy or budget success probability. Whether free/urgent pulls, unknown initial pity, and the 120-pull featured guarantee are included or excluded from each statistic has not been verified; those definitions need checking before drawing conclusions about the simulation's mechanics.

The payload's methodology fields include stale-player counts, median time since import, and a half-life parameter. These describe a source with incomplete/stale records and estimated values, not a random sample of all players. The estimates must remain separate from observed data. This is a snapshot of public community aggregates, not individual histories or a complete historical database.
