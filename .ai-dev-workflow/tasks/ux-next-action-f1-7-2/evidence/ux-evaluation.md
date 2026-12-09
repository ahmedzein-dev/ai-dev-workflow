# F1.7.2 usability evaluation (S6) — wording comparison, no improvement claim

Source: the same disposable task (`demo`, DISCOVERY stage) rendered with the installed engine v1.0.4 (before) and with this worktree's engine (after), 2026-12-09. Baseline reference: `f171-baseline-reference.md` (F1.7.1 bounded UX-A and replacement UX-B baselines; not repeated).

| Item | Before (v1.0.4) | After (F1.7.2) | Label |
|---|---|---|---|
| `status <task>`: where the next action appears | line 5 of 6, after status and two "not valid" approval lines | line 1 (`Next: Resolve before moving to DEPENDENCIES: ...`), then task, done, attention, why, then, more | Measured (line position) |
| `status <task>`: names the blocking items and the command | generic stage guidance only | names each missing item with its exact command | Measured (text inspection) |
| Refusals with no unique safe action (`approve plan` too early, unknown stage, `close` too early) | one line | byte-identical to before | Measured (output comparison; EC-7) |
| Detail available | unconditional | `status <task> --details` | Measured |
| Time to first useful result, user effort in commands, questions, interaction counts | recorded for UX-A and UX-B in F1.7.1 | not re-measured for F1.7.2: no fresh UX-A or UX-B run was performed | Unavailable |
| Wording clarity for a real user | n/a | not tested with users | Unavailable |

Conclusion: the output ordering and content changed as specified; this is a wording and ordering change, not a measured improvement in effort or outcome quality. No improvement or productivity claim is made. The F1.7.1 baseline remains valid for any later like-for-like run.
