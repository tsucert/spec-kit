---
description: Implementation is off under the internal-portal preset. Stop after tasks.
---

## User Input

```text
$ARGUMENTS
```

## Outline

Do not write product code. Do not edit application source, tests, or project files.

Tell the user that the `internal-portal` preset stops at `tasks.md`. A later coding-agent session can take that file. This command does not start that session.

## Done When

- [ ] No source file was created or modified
- [ ] The user was told implementation is off
