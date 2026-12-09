# Internal Portal preset

Adapts Spec Kit for a Dashboard Agent `BR-vN.json` handoff. The business interview already happened. This preset projects that file into `spec.md`, then lets plan and tasks run against the Internal Portal repository.

Implementation stays off. Remove or replace the `speckit.implement` override when a coding agent should run.

## Install

From a Spec Kit project (for this work, the Internal Portal repo):

```bash
specify preset add internal-portal
```

From a source checkout of this repository, the same command finds `presets/internal-portal`.

## Import a handoff

In the project agent:

```text
/speckit.import-br C:\path\to\BR-v1.json
```

Or run the projector directly:

```bash
python .specify/presets/internal-portal/scripts/import_br.py --br C:\path\to\BR-v1.json
```

The script writes `specs/NNN-<solution>/spec.md`, copies the JSON beside it, and points `.specify/feature.json` at that directory. It does not rewrite Confirmed text. Pass `--update` to refresh the latest directory for that solution instead of allocating a new number.

## What each step may do

| Command | Behavior |
| --- | --- |
| `speckit.import-br` | Project the handoff. Do not plan. |
| `speckit.plan` | Cite `BR-<id>`, name one primary project, park assumed and undecided items. |
| `speckit.tasks` | Tasks only from accepted decisions whose ids are Confirmed. |
| `speckit.implement` | Stop. Do not edit application source. |
| `speckit.constitution` | Keep the Internal Portal section verbatim. |

`speckit.analyze` is unchanged.
