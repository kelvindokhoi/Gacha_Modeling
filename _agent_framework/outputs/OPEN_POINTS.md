# Open points for the group

Decisions only the group can make. Each changes what the report says; some change results.

## Change results (rerun `simulations.py` after deciding)

1. **Endfield income is the wrong game's number.** `gacha_sim.py` uses Endfield F2P 21 / Monthly Pass 31 per patch, citing playerauctions. On that page, 21/31 are the **original Arknights** figures. Endfield's are about **17 (F2P) and 31 (monthly card) per 30 days**. HSR's 100/125 are for a **44-day** version (4.6, 28 Sep–10 Nov 2026), assuming maximum participation. Pick one time unit for both games (per 30 days, or per patch with each game's patch length) and fix `pull_budget`.
2. **Accounting A never spends saved pulls.** Under A, `play_patch` caps patch 2 at the new budget, so paid pulls saved from patch 1 just pile up. Under B, they're spent. Decide whether A should let saved pulls be used in patch 2 (cap = new budget + saved), or keep it and say so.

## Change wording only

3. **ADR-003 is out of date.** It still calls the income budgets 90/110 placeholders. Update it, or mention the change in the report.
4. **Bibliography.** The income pages, the two tracker datasets and the Endfield soft-pity sources (Talos Wiki, Game8) aren't in the proposal's references [1]–[7]. Add them.
5. **Markov chain wording.** The state diagrams group pity into zones (base, soft, hard). The exact chain is on (pity, guarantee), because the chance inside a zone depends on the exact pity. Decide whether to call the diagrams a Markov chain or a summary of one.
6. **Forced 120th Endfield drop resets pity.** This is assumed from the Talos Wiki, not confirmed in game.
7. **Endfield observed rate.** About 1.3% per pull before soft pity (mean 1.34% over pulls 1–65, from `results/01_pull_chance.csv`), against the model's 0.8%. The decision was to report it as a limitation.
8. **Which conclusions to keep.** The Task 3 and Task 4 packs list candidate takeaways marked "[Group decides wording and which to keep]".

## The group writes

- All report prose.
- Task 2 reflection answers: process, why this approach, changes, easy parts, challenges. The packs give facts from the ADRs and the git history; the "easy parts" facts are neutral on purpose.
