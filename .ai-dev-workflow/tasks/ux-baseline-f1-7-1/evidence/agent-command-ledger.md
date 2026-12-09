# Sanitized execution-agent command evidence

The private CLI trace captures completed agent shell calls. Each shell-call event is listed below, followed by a separate row for every recognizable AIDevWorkflow CLI subinvocation. A shell call can bundle other executed commands; a successful shell exit is evidence for the overall call, not a separately recorded exit for every subcommand. Other subcommands and controlled-integrator commands have no complete invocation-level durable trace, so their total is **unavailable**. This is a reproducible agent subset, not a whole-run command total. Absolute paths, raw outputs and session IDs remain private.

## UX-A — agent shell events

| Turn | Event | Purpose | Workflow verbs in event | Shell exit |
|---:|---:|---|---|---:|
| 1 | 1 | Read source/instructions/records | — | 0 |
| 1 | 2 | Read source/instructions/records | — | 0 |
| 1 | 3 | Search/list fixture files | — | 0 |
| 1 | 4 | Workflow | status | 0 |
| 1 | 5 | Read source/instructions/records | — | 0 |
| 1 | 6 | Read source/instructions/records | — | 0 |
| 1 | 7 | Workflow | new | 0 |
| 1 | 8 | List task files | — | 0 |
| 1 | 9 | Read source/instructions/records | — | 0 |
| 1 | 10 | Inspect Git status | — | 0 |
| 1 | 11 | Workflow | discover | 0 |
| 1 | 12 | Workflow | stage | 0 |
| 1 | 13 | Workflow | status | 0 |
| 1 | 14 | Write fixture artifact/code | — | 0 |
| 1 | 15 | Workflow | stage | 0 |
| 1 | 16 | Workflow | status | 0 |
| 1 | 17 | Write fixture artifact/code | — | 0 |
| 1 | 18 | Workflow | spec-check | 0 |
| 1 | 19 | Workflow | review | 0 |
| 1 | 20 | Workflow | spec-check | 0 |
| 1 | 21 | Workflow | stage | 0 |
| 1 | 22 | Workflow | status | 0 |
| 1 | 23 | Fingerprint artifact | — | 0 |
| 2 | 24 | Malformed shell attempt | — | 127 |
| 2 | 25 | Malformed shell attempt | — | 127 |
| 2 | 26 | Malformed shell attempt | — | 1 |
| 2 | 27 | Read source/instructions/records | — | 0 |
| 2 | 28 | Workflow | scope | 0 |
| 2 | 29 | Workflow | status | 0 |
| 2 | 30 | Read source/instructions/records | — | 1 |
| 2 | 31 | Inspect Git status | — | 0 |
| 2 | 32 | Write fixture artifact/code | — | 0 |
| 2 | 33 | Workflow | plan-check | 0 |
| 2 | 34 | Workflow | stage | 0 |
| 2 | 35 | Workflow | status | 0 |
| 2 | 36 | Fingerprint artifact | — | 0 |
| 3 | 37 | Workflow | status | 0 |
| 3 | 38 | Fingerprint artifact | — | 0 |
| 3 | 39 | Workflow | scope | 0 |
| 3 | 40 | Workflow | preflight | 0 |
| 3 | 41 | Workflow | step | 0 |
| 3 | 42 | Workflow | stage | 0 |
| 3 | 43 | Workflow | status | 0 |
| 3 | 44 | Read source/instructions/records | — | 0 |
| 3 | 45 | Workflow | run | 0 |
| 3 | 46 | Workflow | run | 0 |
| 3 | 47 | Workflow | run | 0 |
| 3 | 48 | Workflow | run | 0 |
| 3 | 49 | Local task script or record edit | — | 0 |
| 3 | 50 | Workflow | stage | 0 |
| 3 | 51 | Workflow | status | 0 |
| 3 | 52 | Workflow | scope | 0 |
| 3 | 53 | Read source/instructions/records | — | 0 |

**Observed:** 53 completed agent shell events; 4 nonzero shell exits.

### Stable CLI subinvocations in the agent trace

| Turn | Parent shell event | Invocation | Verb / purpose | Parent shell exit |
|---:|---:|---:|---|---:|
| 1 | 4 | 1 | `status` | 0 |
| 1 | 7 | 1 | `new` | 0 |
| 1 | 11 | 1 | `discover` | 0 |
| 1 | 12 | 1 | `stage` | 0 |
| 1 | 13 | 1 | `status` | 0 |
| 1 | 15 | 1 | `stage` | 0 |
| 1 | 16 | 1 | `status` | 0 |
| 1 | 18 | 1 | `spec-check` | 0 |
| 1 | 19 | 1 | `review` | 0 |
| 1 | 20 | 1 | `spec-check` | 0 |
| 1 | 21 | 1 | `stage` | 0 |
| 1 | 22 | 1 | `status` | 0 |
| 2 | 28 | 1 | `scope` | 0 |
| 2 | 29 | 1 | `status` | 0 |
| 2 | 33 | 1 | `plan-check` | 0 |
| 2 | 34 | 1 | `stage` | 0 |
| 2 | 35 | 1 | `status` | 0 |
| 3 | 37 | 1 | `status` | 0 |
| 3 | 39 | 1 | `scope` | 0 |
| 3 | 40 | 1 | `preflight` | 0 |
| 3 | 41 | 1 | `step` | 0 |
| 3 | 42 | 1 | `stage` | 0 |
| 3 | 43 | 1 | `status` | 0 |
| 3 | 45 | 1 | `run` | 0 |
| 3 | 46 | 1 | `run` | 0 |
| 3 | 47 | 1 | `run` | 0 |
| 3 | 48 | 1 | `run` | 0 |
| 3 | 50 | 1 | `stage` | 0 |
| 3 | 51 | 1 | `status` | 0 |
| 3 | 52 | 1 | `scope` | 0 |

**Observed CLI subinvocations:** 30; `discover` 1, `new` 1, `plan-check` 1, `preflight` 1, `review` 1, `run` 4, `scope` 3, `spec-check` 2, `stage` 6, `status` 9, `step` 1. The task ID is the scenario task named in `fresh-run-ledger.md`; `status` calls without an ID queried the active fixture. Parent shell exit is supplied for traceability but is not an independent subcommand result.

## UX-B — agent shell events

| Turn | Event | Purpose | Workflow verbs in event | Shell exit |
|---:|---:|---|---|---:|
| 1 | 1 | Read source/instructions/records | — | 0 |
| 1 | 2 | Search/list fixture files | — | 0 |
| 1 | 3 | Workflow | status | 0 |
| 1 | 4 | Inspect Git status | — | 0 |
| 1 | 5 | Workflow | new | 0 |
| 1 | 6 | Workflow plus bundled task command(s) | discover, stage, status | 0 |
| 1 | 7 | Workflow plus bundled task command(s) | discover | 0 |
| 2 | 8 | Workflow plus bundled task command(s) | status | 0 |
| 2 | 9 | Local task script or record edit | — | 0 |
| 2 | 10 | Workflow plus bundled task command(s) | stage, status | 0 |
| 2 | 11 | Workflow plus bundled task command(s) | spec-check | 0 |
| 2 | 12 | Workflow plus bundled task command(s) | review, spec-check, stage, status | 0 |
| 3 | 13 | Workflow plus bundled task command(s) | status | 0 |
| 3 | 14 | Inspect Git status | — | 0 |
| 3 | 15 | Workflow plus bundled task command(s) | plan-check, stage, status | 0 |
| 3 | 16 | Workflow plus bundled task command(s) | stage, plan-check, stage, status | 0 |
| 4 | 17 | Workflow plus bundled task command(s) | status, preflight | 0 |
| 4 | 18 | Workflow plus bundled task command(s) | step | 0 |
| 4 | 19 | Workflow plus bundled task command(s) | step | 0 |
| 4 | 20 | Workflow plus bundled task command(s) | step, stage, status | 0 |
| 4 | 21 | Workflow plus bundled task command(s) | run, run, run | 0 |
| 4 | 22 | Workflow plus bundled task command(s) | stage, status | 0 |

**Observed:** 22 completed agent shell events; 0 nonzero shell exits.

### Stable CLI subinvocations in the agent trace

| Turn | Parent shell event | Invocation | Verb / purpose | Parent shell exit |
|---:|---:|---:|---|---:|
| 1 | 3 | 1 | `status` | 0 |
| 1 | 5 | 1 | `new` | 0 |
| 1 | 6 | 1 | `discover` | 0 |
| 1 | 6 | 2 | `stage` | 0 |
| 1 | 6 | 3 | `status` | 0 |
| 1 | 7 | 1 | `discover` | 0 |
| 2 | 8 | 1 | `status` | 0 |
| 2 | 10 | 1 | `stage` | 0 |
| 2 | 10 | 2 | `status` | 0 |
| 2 | 11 | 1 | `spec-check` | 0 |
| 2 | 12 | 1 | `review` | 0 |
| 2 | 12 | 2 | `spec-check` | 0 |
| 2 | 12 | 3 | `stage` | 0 |
| 2 | 12 | 4 | `status` | 0 |
| 3 | 13 | 1 | `status` | 0 |
| 3 | 15 | 1 | `plan-check` | 0 |
| 3 | 15 | 2 | `stage` | 0 |
| 3 | 15 | 3 | `status` | 0 |
| 3 | 16 | 1 | `stage` | 0 |
| 3 | 16 | 2 | `plan-check` | 0 |
| 3 | 16 | 3 | `stage` | 0 |
| 3 | 16 | 4 | `status` | 0 |
| 4 | 17 | 1 | `status` | 0 |
| 4 | 17 | 2 | `preflight` | 0 |
| 4 | 18 | 1 | `step` | 0 |
| 4 | 19 | 1 | `step` | 0 |
| 4 | 20 | 1 | `step` | 0 |
| 4 | 20 | 2 | `stage` | 0 |
| 4 | 20 | 3 | `status` | 0 |
| 4 | 21 | 1 | `run` | 0 |
| 4 | 21 | 2 | `run` | 0 |
| 4 | 21 | 3 | `run` | 0 |
| 4 | 22 | 1 | `stage` | 0 |
| 4 | 22 | 2 | `status` | 0 |

**Observed CLI subinvocations:** 34; `discover` 2, `new` 1, `plan-check` 2, `preflight` 1, `review` 1, `run` 3, `spec-check` 2, `stage` 8, `status` 11, `step` 3. The task ID is the scenario task named in `fresh-run-ledger.md`; `status` calls without an ID queried the active fixture. Parent shell exit is supplied for traceability but is not an independent subcommand result.
