## Business requirements handoff

If `$ARGUMENTS` is a path to a JSON file, or the file's `recordType` is `business-requirements-handoff`, do not follow the rest of this command.

Run `python .specify/presets/internal-portal/scripts/import_br.py --br "<path>"` from the project root, then stop. Do not rewrite the generated `spec.md`. Do not interview. Do not invent requirements around `Assumed` or `RequiresClarification` items.

A normal natural-language specification may continue below only when the input is not a business-requirements handoff.
