## Internal Portal task gates

Follow the rest of this command, and also apply these gates. Do not write product code.

1. Read `plan.md` **Requirement decisions** and **Parked**, and the spec trace.
2. Create a task only for an `Accepted` decision whose cited `BR-<id>` values are `Confirmed` in `spec.md`.
3. Do not create tasks for **Parked** rows, Assumed ids, RequiresClarification ids, or simulated mock behavior.
4. Every task names the plan's **Primary project** and includes a file path under that project. Include the `BR-<id>` values the task satisfies.
5. If the plan has no accepted host decision, do not invent tasks that touch both `FormsAPI` / `FormsUI` and `Core Apps`.
6. Do not run `__SPECKIT_COMMAND_IMPLEMENT__`.
