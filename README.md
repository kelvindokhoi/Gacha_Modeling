# Monte Carlo modeling of HSR and Endfield

Python implementation of the supplied project proposal, with CZN excluded. Open `Gacha_Modeling.ipynb` for the guided workflow. The code models limited character banners, executes two successive banners, saves reproducible summaries, and compares hypotheses. One modeled patch contains one targeted banner; banner schedules with multiple targets need explicit additional transitions.

## Run

From this directory:

```powershell
python -m pip install -r requirements.txt
python -m unittest -v
python gacha_model.py --trials 10000 --seed 2026 --output results
python -m jupyterlab Gacha_Modeling.ipynb
```

For a quick run use `--trials 200`. The default is 10,000 trials **per configuration**. The full matrix includes six equal budgets, two illustrative income tiers, accounting A/B, two patches, HSR pity and featured-rate hypotheses, and refund sensitivity. All seeds, rule settings, and income inputs are archived in `results/run_config.json`.

## What is implemented

- HSR: 0.6% base rate, 90-pull hard pity, 50/50 and next-top-rarity featured guarantee; pity, guarantee, collection, currencies, and unspent ordinary pulls carry forward.
- Endfield: proposal baseline of 0.8%, 80-pull hard pity, a separate first-regular-featured guarantee at 120 regular pulls, ten urgent attempts after 30 regular pulls, ten next-banner tickets after 60, and one potential token every 240 regular pulls. Urgent attempts use base top-rarity odds and neither increment nor reset regular pity. An urgent featured drop does not consume the regular 120-pull guarantee.
- Accounting A caps total executed attempts, including urgent attempts, at x. Accounting B spends x starting pulls plus earned attempts. Urgent attempts, expiring tickets, and refunds are used before ordinary pulls. Under A, saved ordinary pulls carry to Patch 2, so its available balance may exceed the new allowance although its attempt cap remains x. Refund exchange limits reset per modeled banner.
- Mean, median, 75th/90th/95th percentiles of first-copy attempts; successful-only conditional distributions and separate uncensored first-copy simulations; success probabilities with Wilson 95% intervals; copy distribution, expected duplicates, tokens, refunds, and spending.
- HSR hypotheses: linear +0.06 absolute probability starting at pull 74 or 75; separately a 56.25% featured probability. These are sensitivity assumptions, not verified mechanics. A threshold receives the first increment. The baseline omits undisclosed soft pity and is not expected to reproduce the published consolidated 1.6% rate.

## Inputs that are not supplied by the proposal

`income_ledgers.json` uses **illustrative** 60-pull F2P and 80-pull monthly scenarios for both games. Patch lengths are also placeholders. Replace recurring entries, allowances, and pass rewards with documented counts and pull equivalents. The ledger floors aggregate pull equivalents once per patch; fractional premium-currency income is not carried between patches. Pulls and modeled refund currency do carry. This approximation should be replaced for exact currency-level budgeting.

The default refund table is disabled. The sensitivity experiment uses an explicitly illustrative table: 0 on first acquisition; 5 for prior copy counts 1–5; 20 thereafter; cost 20 per pull and a ten-exchange cap. **These values are not an assertion of either game's shop rules.** Replace `refund_by_prior_copies`, `refund_cost`, `refund_shop_limit`, and `off_banner_pool` using `dataclasses.replace` for verified experiments.

Only top-rarity character identities and their duplicate refunds are modeled. Other outcomes are aggregated; lower-rarity guarantees, character/item pools, lower-rarity refunds, Endfield quota conversions, discounted shop tiers, and time-dependent shop resets need additional sourced tables and transitions. Consequently refund sensitivity is an abstract experiment, not a full in-game refund estimate. The top-rarity off-banner pool is seven equally weighted placeholder identities. Ownership persists across patches, but past featured characters are not automatically inserted into later off-banner pools. Set explicit pools for roster-specific analysis.

Endfield's urgent ten-pull has a lower-rarity guarantee in the official notice. That does not affect the top-rarity-only model; its lower-rarity refund consequences are omitted. The 240 reward is a potential token, tracked separately from actual copies and not exchanged for a duplicate refund. A token does not acquire a missing character. The code assumes the forced 120th regular drop resets regular top-rarity pity. Confirm this interaction against archived in-game rules before treating it as verified.

## Public-data comparison

No public player records are bundled or fabricated. `compare_observed(path, rules)` accepts a CSV with a `pity` column containing **complete intervals between consecutive top-rarity Character Event drops**, in pulls (1–90 for HSR). Exclude the first interval if its starting pity is unknown and exclude unfinished intervals. Do not feed first-featured waiting times or aggregate frequency tables to this function. It returns KS distance and Wasserstein distance in pulls; no continuous-distribution KS p-value is claimed for discrete, self-selected records. Archive source URL, export date, banner filters, and preprocessing with your data. The empirical milestone remains pending actual records.

## Source notes

The supplied proposal is the primary modeling specification. Selected official pages were checked on December 2, 2026:

- https://endfield.gryphline.com/en-us/news/4499 — urgent recruitment base rates and separation from the first-featured guarantee.
- https://endfield.gryphline.com/en-us/news/4489 — urgent recruitment, next-banner dossier conversion to ten tickets and expiration, and 240-pull token reward.
- https://support.hoyoverse.com/hc/en-us/articles/50913710696217-How-does-the-pity-system-work-for-different-banners-and-reruns — HSR base/consolidated rates and hard pity. This page does not document the proposed hidden curve or 56.25% hypothesis.

Endfield 0.8%/80/120 and HSR character 50/50 carryover settings are transcribed from the proposal; the linked pages do not fully verify every parameter. Archive current in-game banner details before making real-game predictive claims. This implementation provides the code and experiment workflow, not a completed empirical study or final written report.

## Distribution plot axes

`results/first_copy_histogram.png` shows number of pulls on the horizontal axis and count of trials on the vertical axis. Each bar represents exactly one pull count. Separate panels show each game/model; their count scales may differ. Every panel includes all uncensored first-copy trials.
