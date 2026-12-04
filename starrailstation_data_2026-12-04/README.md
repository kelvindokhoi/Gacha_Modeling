# Star Rail Station historical banner aggregates

Snapshot collected on December 4, 2026 for comparison with the HSR simulation.
Source: https://starrailstation.com/en/warp#char_event

## Character banner group

Start in `character_banners/`: it groups all 150 character banners together (146 ordinary and 4 collaboration). Of those, 146 are completed and 4 are active. The combined completed distribution contains 16,777,012 five-star results at pity 1�90. `category_inferred_from_id` in `banners.jsonl` distinguishes ordinary and collaboration characters when a subgroup comparison is needed.

`other_banners/` holds the 152 light-cone, standard, beginner, and collaboration light-cone responses separately; none enter the character distribution. The files listed below, except the shared configuration, manifest, validation, and downloader, are inside each group folder.

## Contents

- `raw/warp_config.json`: complete banner configuration returned by the site.
- `character_banners/raw/banner_<id>.json` and `other_banners/raw/banner_<id>.json`: unmodified response bytes from `https://starrailstation.com/api/v1/warp_fetch/<id>`, one request per configured banner. Includes all returned statistics, item counts, distributions, and companion fields.
- `manifest.json`: source URLs, retrieval timestamps in UTC, HTTP status, and SHA-256 hashes. The server's configuration timestamp determines whether each banner was completed or active.
- `banners.jsonl`: one JSON object per configured banner, with metadata and scalar statistics. Categories are inferred from the site's banner ID families and labeled accordingly.
- `pity_distributions.jsonl`: one JSON object per banner and pity value. Source fields that are absent remain `null`; no missing source values are silently replaced with zero.
- `daily_pulls.jsonl`: daily pull totals indexed by banner day, not calendar date. Companion series are retained only in raw files, avoiding duplication in this table.
- `completed_character_distribution.json`: pooled five-star pity histogram for completed ordinary and collaboration character-event banners together (ID families 2xxx and 5xxx), with normalized probability, CDF, exposure, and observed hazard at pity 1–90. Missing histogram bins are treated as zero only in this derived pooled file. Active, permanent, light-cone, and beginner banners are excluded. Collaboration character banners are included. This pooled file exists only inside `character_banners/`. Out-of-range counts are recorded separately.
- `validation.json`: coverage, download failures, row counts, and discrepancies between each source histogram sum and its reported five-star total.
- `download.py`: standard-library downloader and table builder. Run `python download.py` to resume an interrupted download or regenerate derived files from saved responses. Existing responses and configuration are reused, so this does not refresh a snapshot in place.

## Comparing with the simulation

Use `completed_character_distribution.json` for the distribution of pulls since the previous **any five-star** result. `probability` is the observed histogram normalized over 1–90; `observed_hazard` is five-star count divided by observed pull exposure at that pity. These are different quantities. To compare the model's per-pull chance curve, use the hazard; to compare waiting times, use probability/CDF.

```python
import json
from pathlib import Path

folder = Path(__file__).resolve().parent / 'starrailstation_data_2026-12-04' / 'character_banners'
observed = json.loads((folder / 'completed_character_distribution.json').read_text())
rows = observed['distribution']
pity = [row['pity'] for row in rows]
probabilities = [row['probability'] for row in rows]
observed_cdf = [row['cdf'] for row in rows]
```

Do not compare this directly with `first_copy_pull`, featured-copy counts, or budget success probability: those involve the featured selection and guarantee as well as five-star pity. Keep counts as weights rather than expanding millions of observations into a list. Per-banner tables support comparison by period or ordinary/collaboration category. The combined file pools both categories by request; compare subgroups separately when testing mechanics that may differ.

## Scope and limitations

These are current aggregates for past banners, not archived snapshots of what the site reported on arbitrary past dates. They represent voluntary tracker uploads, not all HSR players. The API returns aggregated records, not individual player histories; unknown initial pity, unfinished intervals, repeated players across banners, and source filtering cannot be audited from these aggregates. User counts must not be summed as unique people.

The raw data can include observations beyond the nominal pity cap and differences between histogram sums and reported totals. Raw values are preserved. Only the pooled comparison file restricts five-star pity to 1–90 and reports excluded counts. Source four-star rate fields are retained as reported and should not be assumed to have the same denominator as five-star rates. These data alone do not establish official mechanics or unbiased statistical confidence intervals.

The downloader uses the public read endpoint without authentication, omits the optional comparison parameter, and spaces requests to keep traffic modest. No private warp history is included. See `validation.json` for actual coverage rather than assuming every configured banner returned statistics.
