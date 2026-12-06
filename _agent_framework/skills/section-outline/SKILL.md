---
name: section-outline
description: Facts-and-outline pack for one report task; the group writes the prose.
---

# Section outline

## Format

```markdown
# Task N: <name>, facts and outline

## <Requirement 1, in the task's words>
What this part has to show: <one line, from the task text or rubric>
- <fact> (source: results/04_budget_results.csv, HSR / Equal pulls / 120 / A / patch 1, chance_of_featured_percent)
- <fact> (source: gacha_sim.py, current_rate)
- Suggested figure: results/01_pull_chance.png

## <Requirement 2>
...

## Figures and tables to include
| File | What it shows | Where it fits |

## Open points for the group
- <decisions or answers only the group can give>
```

## Rules

- One heading per requirement in `tasks.txt`, in the same order.
- Facts are short and specific: the number, its unit, what it's of. Example: "HSR, 120 pulls, patch 1: 67.1% chance of the featured character (95% 66.2–68.0)".
- Reflection questions get facts only, under **[Group answers in own words]**. For example, from the history: "The first engine let pity keep climbing after a lost 50/50 (ADR-001, bug 3)". Don't write how the group felt or what they found easy.
- Equations go in LaTeX with each symbol defined once.
- Parameter tables list the value, unit and source for each parameter, so Task 3's "I should be able to recreate your results" is covered.
- Map each rubric row to the headings that support it, in a short table at the end.
