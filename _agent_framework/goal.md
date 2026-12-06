# Goal

Facts-and-outline packs for Task 2, Task 3 and Task 4 (see `../tasks.txt` and `../Task 3 rubric.pdf`), in `outputs/`, that the group can write the report from without looking anything up.

## Done when (evaluator checklist)

Each line needs evidence, not just "done".

- [x] Full run finished at 10,000 trials, and `results/05_validation_checks.csv` shows every check passing. Evidence: the headline file's validation line.
- [x] `outputs/Task2_model_description_outline.md` covers every Task 2 bullet: structure (equations, representations, algorithms), programs, process, testing, changes, easy parts, challenges.
- [x] `outputs/Task3_simulations_outline.md` covers the intro and justification, detailed results with every initial condition, parameter and seed needed to reproduce them, and conclusions and recommendations.
- [x] `outputs/Task4_final_writeup_outline.md` covers Introduction and Background (including prior work), Model Description, Results and Conclusions (solutions, limitations, further work).
- [x] Every number in the outlines matches `results/` or the code. Evidence: `outputs/verification_report.md` with zero mismatches.
- [x] The rubric rows (math approach, model structure, implementation, writing, technology) each map to where the outline supports them.
- [x] Known limitations are listed: Endfield data mismatch, refunds and CZN dropped, A-accounting overshoot, soft-pity source disagreement.
- [x] No report prose is written for the group. Reflection points are facts from the history, marked for the group to answer in their own words.

## Blockers

Record any blocker in `log.md` with one of: `missing_evidence`, `needs_user_input`, `run_failed`, `goal_not_met_yet`.

## Evaluation (lead)

All items met. Evidence: `results/00_headline_numbers.txt` (36 of 36), the three outline files, `outputs/verification_report.md`.
Blocker `needs_user_input`: OPEN_POINTS 1 (Endfield income is the wrong game's number) and 2 (accounting A never spends saved pulls) change results. Rerun and rebuild the fact sheet after the group decides.
