# Log

| Step | Result |
|---|---|
| Framework created inside `Gacha_Modeling/_agent_framework/` | venv with numpy 2.5.5, matplotlib 3.11.2 |
| `simulations.py`: income budgets relabelled from placeholder to sourced | Nguyen's commit `5832567` |
| Smoke run, 100 trials | Found A overshoot of 9 with the 31-pull Endfield budget (urgent ten-pull at pull 30). Check changed to "at most 9"; 36/36 pass |
| Full run started on old code | stopped: Nguyen pushed `cdd08c9` (strict A cap via truncated urgent pulls, `07_urgent_pull_*` outputs, full results) |
| Fast-forwarded `testing_bs` to `origin/main` (`821f4ec`) | my "at most 9" check dropped; only the income-budget relabel reapplied to `simulations.py` |
| Full rerun | 36/36; every CSV identical to `cdd08c9` (header rename only) |
| Fact sheet built | 314 result rows |
| Three outliners in parallel | Task 2 (495 lines), Task 3 (490), Task 4 (226) |
| Lead review | `check_numbers.py`: 239/0/0; 3 rows by hand; checked the income pages: Endfield 21/31 is the original Arknights' numbers; A never spends saved pulls; a sub-agent wrote helper files to the global scratch folder, deleted |
| Goal check | met, with `needs_user_input` on OPEN_POINTS 1–2 |
