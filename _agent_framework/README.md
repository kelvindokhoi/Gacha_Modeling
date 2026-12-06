# Agent framework for Gacha_Modeling

A small copy of how DeerFlow works, set up only for this project. Everything it uses lives in this folder. Nothing is installed or saved outside `Gacha_Modeling`.

| DeerFlow piece | Here |
|---|---|
| Lead agent plans, delegates, checks | `agents/lead.md` |
| Sub-agents with their own context | `agents/*.md` briefs, run as separate workers |
| Skills loaded per job | `skills/<name>/SKILL.md` |
| `/goal` with an evaluator that needs evidence | `goal.md` |
| To-do list | `todo.md` |
| Long-term memory | `memory.md`: project facts and decisions |
| Sandbox `workspace/` and `outputs/` | `workspace/` (scratch, gitignored), `outputs/` (deliverables) |
| Isolated runtime | `.venv/` (numpy, matplotlib; gitignored) |
| Run log | `log.md` |

## How a run goes

1. The lead reads `goal.md`, `memory.md` and `todo.md`.
2. It runs the experiments with `.venv/Scripts/python.exe simulations.py`. Numbers only come from `results/`.
3. It hands each section to a sub-agent with a brief from `agents/` and the matching skill. Sub-agents only see what the brief gives them.
4. The verifier checks every number in every outline against `results/` and the code (`skills/verify-facts`).
5. The lead checks `goal.md`. If a condition isn't met, it names the blocker (`missing_evidence`, `needs_user_input`, `run_failed`, `goal_not_met_yet`) and either continues or asks Moe.
6. Each step is logged in `log.md`.

## Writing rule

Outputs are facts and outlines, not prose. Moe and the group write the report text. Each outline bullet is a fact with its source (file and column, or file and line), plus what the section needs to say, so the writer doesn't have to look anything up.

## Removing it

Delete this folder. Nothing else depends on it.
