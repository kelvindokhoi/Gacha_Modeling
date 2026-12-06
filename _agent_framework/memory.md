# Memory: project facts and decisions

Long-lived facts for any agent working on this project. Update when a decision changes.

## People and style
- Group project, MTH305 Project 4. Moe plus teammates (Nguyen Do commits the data and budgets).
- The group writes all report prose. Agents produce facts and outlines only.
- Code style in this repo: no comments in new code, descriptive names, no type declarations.

## Structure
- `gacha_sim.py`: engine. `GachaSystem`, `HSR_params`, `AE_params`. Fixes recorded in `ADR/ADR-001_gacha_sim_fixes.md`.
- `monte_carlo_sim.py`: game-agnostic Monte Carlo math (ADR-002).
- `simulations.py`: experiments, writes `results/`.
- `engine_diagrams.py`: traces the engine and draws `diagrams/`.
- Scope: `ADR/ADR-003_project_scope.md`. HSR and Endfield only; CZN dropped for now; duplicate refunds dropped.
- Observed data: `starrailstation_data_2026-12-04/` (HSR), `trackmypulls_endfield_data_2026-12-04/` (Endfield).

## Decisions to remember
- Soft-pity formula kept: `soft_pity_start = s` gives the first boost on pull `s + 2`. Experiments set the first boosted pull directly (HSR 74/75/76, Endfield 66).
- Both Endfield 30 and 60 rewards are immediate urgent ten-pulls (the 60 one is really next-banner tickets; ruled not to matter).
- The failsafe (featured kept in the loss pool) is tested on both games: 56.25% HSR, 55.6% Endfield.
- Accounting A caps attempts at the budget. Nguyen's fix (`cdd08c9`): `pull(urgent_pull_limit=...)` only runs the urgent pulls that still fit under A's cap, so A never overshoots. B spends the paid budget and adds urgent pulls on top. HSR has no free pulls, so A = B there.
- Endfield urgent-pull counting is reported two ways in `results/07_urgent_pull_*` (excluded vs included immediately); exploratory, see ADR-003 "Still open".
- First-copy pull is counted in regular pulls; an urgent-pull win counts as the regular pull that triggered it (30 or 60).
- Income budgets per patch (from Nguyen's sources in `gacha_sim.py`): HSR F2P 100, Monthly Pass 125; Endfield F2P 21, Monthly Pass 31.
- Endfield observed pre-soft-pity drop rate is about 1.3% vs the model's 0.8%. Decision: run as is and report it as a limitation.
- Seed: `gacha_sim.SEED`; each scenario gets `seed_from_labels(SEED, model, budget type, budget)`.
