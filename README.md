# Monte Carlo modeling of gacha systems

MTH305 Project 4. We simulate limited character banners in Honkai: Star Rail (HSR) and Arknights: Endfield to see how pity, the 50/50, guarantees and milestone rewards change how many pulls a featured character takes, how often a budget is enough, and how many duplicates come out of it.

## Files

| File | What it is |
|---|---|
| `gacha_sim.py` | The game engine. `GachaSystem` handles one pull at a time: pity, soft and hard pity, the 50/50 and Endfield's milestone rewards. `HSR_params` and `AE_params` hold each game's rules. |
| `starrailstation_data_2026-12-04/` | Public HSR warp statistics collected on December 4, 2026. Regular and collaboration character banners are grouped in `character_banners/`. |

## Planned structure

The engine, the Monte Carlo code and the experiments stay in separate files:

| File | Role | Status |
|---|---|---|
| `gacha_sim.py` | Game engine: the pull rules for each game | In progress |
| Monte Carlo module | Runs trials, handles seeds, and computes summary statistics. Knows nothing about the games. | Not started |
| `simulations.py` | Combines the two: budgets, accounting, patches, plots, and the comparison with the observed HSR data | Not started |

The observed data is aggregate histograms, not individual pull records, so the comparison should weight simulated waiting times against the pooled five-star histogram and the per-pull chance against the observed hazard.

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
