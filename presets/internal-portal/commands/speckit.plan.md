## Internal Portal planning gates

Follow the rest of this command, and also satisfy these gates before reporting completion. Do not read `secrets.json`, `local.settings.json`, `.env`, or values inside `appsettings*.json`.

1. Read the feature `spec.md`, including **Business requirements trace**, **Assumptions**, **Parked**, and **Out of scope**.
2. Fill **Requirement decisions** and **Parked** in `plan.md`.
3. Every accepted decision cites one or more `BR-<id>` values. A decision that cites an Assumed or RequiresClarification id cannot be `Accepted`.
4. Name exactly one **Primary project**, a path that exists in this repository, such as `Core Apps/AppsApi` or `FormsAPI`. Do not place the feature in both the Forms platform and Core Apps unless an accepted decision names the seam.
5. Leave simulated mock behavior in **Parked** or **Out of scope**. It is not a design decision and it does not become a task.
6. Undecided integrations (`decidedHere` is false, or the spec marks them parked) stay parked until this plan records a decision. That decision still cites the business-requirement id.
7. Do not run `__SPECKIT_COMMAND_IMPLEMENT__`. This preset stops at the plan and, only when asked, at tasks.
