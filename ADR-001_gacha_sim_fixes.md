# ADR-001: Fixes to the GachaSystem pull engine

Status: Accepted and applied in commit `fe14577`. The first full results using the fixed engine are in commit `f33e1a3`.

Date: December 2, 2026

## Context

`gacha_sim.py` holds our pull engine, the `GachaSystem` class, with parameter sets for Honkai: Star Rail (HSR) and Arknights: Endfield (AE). The Task 2 simulation script will run this engine, so the engine has to follow the rules written in our Project 4 proposal. A review against the proposal turned up these problems:

1. `NUM_TRIALS = 10,000` creates the tuple `(10, 0)`, not the number 10000.
2. The milestone code calls `.find` on a list. Lists don't have `.find`, so every Endfield run crashes once pity reaches 30.
3. Milestones are checked against `pity`. Pity resets after every top-rarity drop and never goes past 80 in Endfield, so the 30 and 60 rewards can fire more than once and the 240 reward can never fire. The proposal counts milestones on cumulative banner pulls.
4. Pity only resets when we win the featured character. After a lost 50/50 it keeps climbing until hard pity.
5. Hard pity always hands out the featured character. In both games hard pity guarantees a top-rarity drop, and that drop still goes through the 50/50.
6. There is no guarantee after a lost 50/50. HSR guarantees the featured character on the next top-rarity drop after a loss.
7. The soft pity bonus is computed before pity is incremented, so the first +6% lands on pull 76 when the hypothesis says 74. The rate also has no upper limit of 1.
8. Endfield's first-featured guarantee at 120 pulls is missing.
9. The 60-pull reward is pulled on the spot. In the game it is 10 tickets for the next banner.
10. The 240-pull token is counted as a featured copy, and wins from the urgent ten-pull never set `first_copy_milestone`.

## Decision

We keep the class and its record-keeping methods. We change the pull logic and add a few state variables. The new code has no comments or type declarations, to match the rest of the file.

### New parameters

Each parameter set gets two more entries:

```python
"guarantee_after_loss": True,
"first_featured_guarantee": None,
```

Endfield uses `False` and `120`. Its milestone rewards get their own names, since 30 and 60 both said `10` before and the code couldn't tell them apart:

```python
"bonus_pull": {
    "milestone": [30, 60, *[240 * (i + 1) for i in range(10)]],
    "extra": ["urgent", "tickets", *["token"] * 10],
},
```

Endfield's `"soft_pity_start"` changes from 65 to 66. The Endfield Talos Wiki's Headhunting page says the boost applies to each pull after 65 pulls without a 6-star, so pull 66 is the first one at 5.8%. With the new `current_rate` below, the threshold pull gets the first increment, so the threshold has to be 66.

Baseline HSR gets `"soft_pity_start": None`. The pull-74 curve is a community rumour, so we run it as a second parameter set rather than baking it into the baseline. `NUM_TRIALS` becomes `10_000`.

### New state

```python
self.guaranteed = False
self.won_featured_on_regular_pull = False
self.next_banner_tickets = 0
self.tokens = 0
```

We need `won_featured_on_regular_pull` because Endfield's notice says an urgent-pull win doesn't use up the 120 guarantee. `first_copy_milestone` alone can't tell the two cases apart.

### Recording wins

`record_win` stops resetting pity. Pity now resets in `pull`, on every top-rarity drop. Both win methods set the first-copy pull if it is still empty.

```python
def record_win(self):
    self.featured_copy += 1
    self.won_featured_on_regular_pull = True
    if self.first_copy_milestone is None:
        self.first_copy_milestone = self.pull_number

def record_extra_win(self):
    self.featured_copy += 1
    if self.first_copy_milestone is None:
        self.first_copy_milestone = self.pull_number
```

### Pull logic

`pull` is split into small methods. Regular pulls and urgent pulls share `wins_featured`, so the 50/50, the guarantee and the 56.25% hypothesis behave the same way everywhere.

```python
def current_rate(self):
    start = self.params["soft_pity_start"]
    bonus_rate = 0
    if start is not None and self.pity >= start:
        bonus_rate = (self.pity - start + 1) * self.params["soft_pity_step"]
    return min(self.params["base_rate"] + bonus_rate, 1)

def wins_featured(self):
    if self.guaranteed:
        self.guaranteed = False
        return True
    if self.pull_helper(self.params["featured_prob"]):
        return True
    others = self.params["number_of_other_high_quality_char"]
    if self.failsafe5050 and self.pull_helper(1 / (1 + others)):
        return True
    self.guaranteed = self.params["guarantee_after_loss"]
    return False

def first_featured_guarantee_due(self):
    cap = self.params["first_featured_guarantee"]
    return cap is not None and self.pull_number == cap and not self.won_featured_on_regular_pull

def pull(self):
    self.pull_number += 1
    self.pity += 1
    if self.first_featured_guarantee_due():
        self.pity = 0
        self.record_win()
        self.record_history()
    elif self.pity >= self.params["hard_pity"] or self.pull_helper(self.current_rate()):
        self.pity = 0
        if self.wins_featured():
            self.record_win()
            self.record_history()
        else:
            self.record_history(False)
    self.claim_bonus()

def urgent_pulls(self):
    for extra_pull_number in range(10):
        self.extra_pull_count += 1
        if self.pull_helper(self.params["base_rate"]):
            if self.wins_featured():
                self.record_extra_win()
                self.record_extra_history(extra_pull_number)
            else:
                self.record_extra_history(extra_pull_number, False)

def claim_bonus(self):
    bonus = self.params["bonus_pull"]
    if bonus is None or self.pull_number not in bonus["milestone"]:
        return
    reward = bonus["extra"][bonus["milestone"].index(self.pull_number)]
    if reward == "urgent":
        self.urgent_pulls()
    elif reward == "tickets":
        self.next_banner_tickets += 10
    elif reward == "token":
        self.tokens += 1
```

With `current_rate`, the threshold pull gets the first increment. HSR under the rumour is 6.6% on pull 74, and CZN would be 5.5% on pull 58 if we ever add it back.

Urgent pulls use the base rate and leave pity alone. That matches the Endfield notice.

### Starting Patch 2

Pity and the guarantee carry over between banners. The per-banner counters reset:

```python
def new_season(self):
    self.season += 1
    self.pull_number = 0
    self.featured_copy = 0
    self.first_copy_milestone = None
    self.won_featured_on_regular_pull = False
```

Tickets saved in `next_banner_tickets` get spent by the Task 2 script in the next patch.

### What stays out of the engine

The budget loop, the trial loop and the A/B accounting go into the Task 2 script. `GachaSystem` only knows how one pull works. That way we can change budgets and accounting rules without touching the pull rules, and the reverse.

## Consequences

The engine will match the proposal for HSR and Endfield, and Endfield runs will stop crashing.

Results will shift once the fixes go in. Pity resetting after a loss and hard pity going through the 50/50 both make the featured character harder to get than the current code says. Any numbers from the old code should be thrown away.

`GachaSystem` gets about 40 lines longer, but each method does one job now. The old `pull` mixed the rate, the 50/50 and the milestones in one block, which made these bugs easy to miss.

Our existing variable names stay the same, so code that reads `featured_copy`, `history` or `first_copy_milestone` still works.

### What happened after applying it

The Task 2 script (`task2_model_data.py`) ran the fixed engine for 10,000 trials per configuration, and all 25 validation checks passed. The longest gap between top-rarity drops never went past hard pity: 90 for HSR and 80 for Endfield. The slowest first copy took 180 pulls for HSR and 120 regular pulls for Endfield. The featured share without a guarantee matched 0.5, or 0.5625 under the hypothesis. The Endfield rewards fired once each at 30, 60 and 240. The fixed engine also agrees with the separate engine in `monte_carlo_simulation.py` on the average first-copy pull for all four models.

With the fixes in, HSR takes 104.7 pulls on average for the first featured copy and Endfield takes 88.2. We have no numbers from the old engine to compare against, because Endfield crashed and the HSR budget loop didn't exist.

## Alternatives considered

We thought about leaving `gacha_sim.py` alone and using the engine in `monte_carlo_simulation.py`. It already follows the proposal and passes the validation checks. We decided against it because `gacha_sim.py` is the model we built ourselves and the one Task 2 asks us to describe.

We also thought about patching the bugs inside the Task 2 script, around the class. That would work for the crash, but the pity and guarantee problems sit inside `pull`, so we'd end up rewriting it anyway, just somewhere harder to find.

## Open questions

Settled: how to count the first-copy pull. The engine still records `first_copy_milestone` in regular pulls, so an urgent-pull win shows up as pull 30. The Task 2 script counts every attempt, urgent pulls included, because that's what a budget pays for. It reports regular-pull numbers in separate columns, so both are available.

Still open: the Endfield soft pity (+5% per pull after 65 pulls) and the pity reset on any 6-star drop, including the forced 120th, come from the Endfield Talos Wiki (https://endfield.wiki.gg/wiki/Headhunting). It's a community wiki, so the report should cite it as that, and the official in-game banner details are the better source if we can archive them. Game8 lists 75.8% on pull 79, which only works if pull 65 already gets the boost, so the sources don't fully agree on which pull is first.
