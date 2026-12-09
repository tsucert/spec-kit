## Internal Portal

### Host selection

This repository contains two product lines. The Forms platform lives in `FormsAPI`, `FormsUI`, and `apps/mobile`. Core Apps lives in `Core Apps/AppsApi` and `Core Apps/index.html`. A plan MUST name one primary project before tasks exist. A plan MUST NOT assign the same feature to both product lines unless an accepted decision records the seam.

### Identity

Live access uses the existing Entra sign-in and delegated permissions. A plan MUST NOT introduce a separate identity stack, or an application identity that can read another person's mailbox, calendar, or chats.

### Secrets

Planning and task generation MUST NOT read `secrets.json`, `local.settings.json`, `.env`, or secret values in `appsettings*.json`. Passwords published in local development docs are not planning context.

### Business requirements

Confirmed statements are constraints. Assumed and RequiresClarification statements stay parked. A plan MUST cite business-requirement ids. Tasks MUST come only from accepted plan decisions that cite Confirmed ids. `__SPECKIT_COMMAND_IMPLEMENT__` MUST NOT run under this preset.

### Synthetic data

Business-requirement mocks use synthetic data. Behavior that the handoff lists as simulated is not an implementation task.
