---
name: verify-facts
description: Check every number in the outlines against results/ and the code.
---

# Verify facts

1. List every number, parameter value and code claim in each outline in `_agent_framework/outputs/`.
2. Open its cited source. For results, read the CSV row it names. For code, read the function or parameter.
3. Mark each one:
   - MATCH: same value at the shown precision
   - MISMATCH: give the correct value and source
   - UNSOURCED: no source given, or the source doesn't contain it
4. Check every `tasks.txt` requirement for Tasks 2–4 has a heading.
5. Flag any sentence that reads as finished report prose written for the group.
6. Write `_agent_framework/outputs/verification_report.md` with a summary count at the top and one table row per item.

`_agent_framework/skills/verify-facts/check_numbers.py` does steps 1–3 automatically for citations in the standard format. Read its output, then check code claims by hand.
