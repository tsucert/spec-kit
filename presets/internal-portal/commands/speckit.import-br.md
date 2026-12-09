---
description: Project a Dashboard Agent BR-vN.json handoff into spec.md without rewriting requirements.
---

## User Input

```text
$ARGUMENTS
```

You **MUST** consider the user input before proceeding (if not empty).

## Outline

1. Take the `BR-vN.json` path from the user input. If no path is present, stop and ask for the file. Do not interview the user for requirements.
2. From the project root, run:

   ```text
   python .specify/presets/internal-portal/scripts/import_br.py --br "<path>"
   ```

   If that script is missing, stop and say the `internal-portal` preset is not installed.
3. Read the JSON the script prints. Open the `spec.md` it names and check that Confirmed, Assumed, and RequiresClarification text still matches the source file.
4. Do not edit `spec.md`. Do not add product behavior. Do not start `__SPECKIT_COMMAND_PLAN__` or `__SPECKIT_COMMAND_IMPLEMENT__`.

## Done When

- [ ] The script exited successfully
- [ ] `spec.md` still matches the handoff
- [ ] No plan, tasks, or code were written
