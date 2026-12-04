# ADR-001: Fixing the GachaSystem pull engine

Status: Accepted. The fixes are applied to `gacha_sim.py` in the working tree and not committed yet.

Date: December 4, 2026

## Context

`gacha_sim.py` is our game engine. `GachaSystem` simulates one pull at a time, and `HSR_params` and `AE_params` hold the rules for Honkai: Star Rail and Arknights: Endfield. A separate Monte Carlo module will run the trials, and `simulations.py` will combine the two. Before building those, we reviewed the engine against our Project 4 proposal and found 15 problems.

Two were already fixed by the time we wrote this. `NUM_TRIALS = 10,000` made a tuple instead of a number, and the milestone code called `.find` on a list, which crashed every Endfield run at 30 pulls (fixed in `11b36c0`).

This record covers what we decided for the other 13.

## Decisions

### Fixed

**Pity resets on every top-rarity drop (bug 3).** Pity used to reset only inside `record_win`, so losing the 50/50 left pity climbing toward hard pity. The reset now happens in `pull`, whenever a top-rarity drop happens, win or lose.

**Hard pity goes through the 50/50 (bug 4).** Hard pity used to hand out the featured character directly. In both games hard pity only guarantees a top-rarity drop, so it now goes through the same featured check as any other drop.

**Guarantee after a lost 50/50 (bug 5).** HSR guarantees the featured character on the next top-rarity drop after a loss, and the old engine didn't model it. There's a new parameter, `guarantee_after_loss`: `True` for HSR, and `False` for Endfield, which has no such rule. The engine tracks it with `self.guaranteed`. The featured check lives in one method, `wins_featured`, which both regular and urgent pulls use, so the 50/50, the guarantee and the failsafe behave the same everywhere.

**Rate cap (bug 7).** The pull chance is now `min(base + bonus, 1)`. It never went over 1 in practice, but the formula should say what it means.

**Milestones count banner pulls (bug 8).** Rewards used to be checked against `pity`. Pity resets on every drop and never passes 80 in Endfield, so the 30 and 60 rewards could fire several times per banner and the 240 reward could never fire. They're now checked against `pull_number`, the regular pulls made on the banner.

**Endfield's 120-pull guarantee (bug 10).** If the featured character hasn't come from a regular pull by pull 120 of a banner, pull 120 gives it and resets pity. There's a new parameter, `first_featured_guarantee`: 120 for Endfield and `None` for HSR. A win on the urgent pulls doesn't use up the guarantee, because Endfield's notice keeps the two separate, so the engine tracks `won_featured_on_regular_pull` on its own.

**The 240 reward is a token (bug 11).** It used to add a featured copy. In the game it's a potential token, so it now goes into a separate `self.tokens` counter, and copies only come from actual drops.

**Urgent wins count as a first copy (bug 12).** A featured win on the urgent pulls added a copy but never set `first_copy_milestone`. `record_extra_win` now sets it if it's empty. The value is the regular pull that triggered the urgent pulls (30), because urgent pulls don't advance `pull_number`.

**Urgent pull counter (bug 13).** `extra_pull_count` was never incremented. It now goes up by one for each urgent pull.

**Starting a new banner (`new_season`).** The proposal runs two patches back to back, so the engine needs a way to move from one banner to the next. `new_season` adds one to `season` and starts a fresh banner. Pity, the 50/50 guarantee and tokens carry over: pity and the guarantee carry between banners in both games, and tokens are something the player keeps. Everything that belongs to one banner resets: `pull_number`, `featured_copy`, `first_copy_milestone`, `won_featured_on_regular_pull`, `history`, `extra_history` and `extra_pull_count`. Resetting `pull_number` also restarts the milestones and Endfield's 120-pull guarantee, which reset per banner in the game. We clear `history` and `extra_history` because their entries hold pull numbers, and once `pull_number` restarts, entries from two banners can't be told apart. Code that needs one banner's history should read it before calling `new_season`.

**No soft pity in the HSR baseline (bug 15).** HoYoverse doesn't publish a soft-pity curve, and the proposal treats pull 74 as a community hypothesis. `HSR_params` now has `"soft_pity_start": None`, and `current_rate` skips the bonus when the start is `None`. The hypothesis runs as an experiment with a modified copy of the parameters.

### Kept as is

**The soft-pity formula (bug 6).** The bonus is computed from pity before the pull is counted, so a start of `s` gives the first boosted pull at `s + 2`. With 74 for HSR that's pull 76, and with 65 for Endfield it's pull 67. Sources don't agree on where the boost starts: the HSR rumour says 74, the Endfield Talos Wiki says 66, and Game8's Endfield numbers point to 65. So we won't pick one answer in code. We'll run experiments that move the first boosted pull from 74 to 76 for HSR and from 66 to 67 for Endfield. Because of the `s + 2` offset, those correspond to `soft_pity_start` values of 72 to 74 and 64 to 65.

**Both early milestones stay as urgent ten-pulls (bug 9).** The 30 and 60 rewards are both stored as `10`, so the engine runs ten urgent pulls at each. In the game, the 60 reward is ten tickets for the next banner. We decided this doesn't matter for our questions, so both stay as immediate urgent pulls.

**The 56.25% failsafe applies to both games (bug 14).** `failsafe5050` re-rolls a lost 50/50 with a `1 / (1 + others)` chance of still getting the featured character. That gives 56.25% for HSR (7 others) and about 55.6% for Endfield (8 others). The rumour is only about HSR, but that's no reason not to test it on Endfield, so the flag stays available for both.

### Code shape

`pull` is split into small methods:

| Method | Job |
|---|---|
| `current_rate` | Base rate plus soft-pity bonus, capped at 1 |
| `wins_featured` | Guarantee, 50/50 and failsafe; sets the guarantee after a loss |
| `first_featured_guarantee_due` | True on pull 120 if no regular-pull featured win yet |
| `pull` | One regular pull: rate, drop, pity reset, history, then rewards |
| `urgent_pulls` | Ten pulls at the base rate that don't touch pity |
| `claim_bonus` | Looks up the reward for the current pull number and applies it |
| `new_season` | Starts the next banner: keeps pity, the guarantee and tokens, resets per-banner counters |

Existing names (`featured_copy`, `history`, `extra_history`, `first_copy_milestone`, `pull_helper`) haven't changed, so code that reads them still works.

## How we tested it

We ran the fixed engine directly, outside any Monte Carlo module:

| Check | Result |
|---|---|
| Longest gap between top-rarity drops (300,000 pulls each) | 90 for HSR, 80 for Endfield |
| Average gap, HSR baseline | 69.4 simulated vs 69.7 exact |
| Featured share of drops without a guarantee | HSR 0.512 (expected 0.5), HSR failsafe 0.569 (0.5625), Endfield 0.504 (0.5), Endfield failsafe 0.555 (0.556) |
| HSR drops right after a loss | 2,359 of 2,359 were featured |
| Slowest first copy, 20,000 trials | 180 regular pulls for HSR (two hard pities), 120 for Endfield |
| First boosted pull | pull 76 for a start of 74, pull 67 for a start of 65, matching `s + 2` |
| Rate at very high pity | capped at 1 |
| HSR baseline rate at pity 89 | 0.6%, so no soft pity |
| Endfield rewards over 480 regular pulls | 20 urgent pulls (from 30 and 60), 2 tokens (from 240 and 480) |
| Urgent-only winners | all 717 had `first_copy_milestone = 30` |
| Copies vs wins | featured copies equal regular plus urgent featured wins; tokens don't add copies |
| `new_season`, 20,000 HSR trials | pity, guarantee and tokens unchanged after the switch, per-banner counters at 0; in the 4,739 trials that carried a guarantee, the next drop was featured every time |
| Endfield second banner, 20,000 trials | slowest first copy 120 regular pulls, so the 120 guarantee resets per banner |
| Endfield second banner, 60 pulls | 20 urgent pulls (the milestones fire again), 1 token carried from the first banner |

## Consequences

Results from the old engine aren't usable. Pity resetting after a loss and hard pity going through the 50/50 both make the featured character harder to get than the old code said, and the Endfield rewards were wrong in ways that changed the counts.

The engine is about 40 lines longer, but each method does one job. Most of these bugs came from the old `pull` doing everything in one block.

The engine can run several banners in a row with `new_season`, but it still doesn't decide how many pulls a player makes. The budget loop, the accounting rules and the trial loop belong in the Monte Carlo module and `simulations.py`, not the engine. Those scripts have to read each banner's results before calling `new_season`, since it clears them.

## Open questions

- Which first boosted pull matches the observed data? The Star Rail Station histograms (`starrailstation_data_2026-12-04/`) and the Endfield data can answer this once the soft-pity experiments run.
- Does the forced 120th drop reset pity in Endfield? We assumed yes, following the Talos Wiki's statement that pity resets on any 6-star drop. The in-game banner details should confirm it.
