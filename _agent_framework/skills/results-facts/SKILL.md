---
name: results-facts
description: Turn results/ and the code into one fact sheet every outline uses.
---

# Results fact sheet

Run:

```
_agent_framework/.venv/Scripts/python.exe _agent_framework/skills/results-facts/build_facts.py
```

It reads `results/*.csv`, `results/00_headline_numbers.txt`, `gacha_sim.py` parameters and `simulations.py` settings, and writes `_agent_framework/workspace/facts.json` and a readable `_agent_framework/outputs/fact_sheet.md`.

Every value in the sheet carries its source (`file`, row key, column). Outlines cite these sources.

Don't type numbers by hand. If a number is missing, add it to the script and rerun.
