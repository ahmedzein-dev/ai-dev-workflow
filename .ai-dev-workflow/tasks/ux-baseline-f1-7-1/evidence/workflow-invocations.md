# Stable workflow CLI invocations observed in execution-agent traces

One row represents one recognizable `workflow.py` invocation from the private agent command trace. Arguments below are limited to safe task IDs, stage/step IDs and check names. Parent shell exit is known for each event; an individual result inside a bundled shell call is not always separately recorded. Other task commands and controlled-integrator commands lack a complete invocation-level trace and remain **Unavailable** as totals. This observed subset does not imply a whole-run total.

## UX-A

| Turn | Shell event | Invocation | Verb | Safe target/argument | Result evidence |
|---:|---:|---:|---|---|---|
| 1 | 4 | 1 | `status` | `active task` | parent shell exit 0 |
| 1 | 7 | 1 | `new` | `fix-unavailable-item-message` | parent shell exit 0 |
| 1 | 11 | 1 | `discover` | `fix-unavailable-item-message` | parent shell exit 0 |
| 1 | 12 | 1 | `stage` | `fix-unavailable-item-message DEPENDENCIES` | parent shell exit 0 |
| 1 | 13 | 1 | `status` | `fix-unavailable-item-message` | parent shell exit 0 |
| 1 | 15 | 1 | `stage` | `fix-unavailable-item-message SPECIFICATION` | parent shell exit 0 |
| 1 | 16 | 1 | `status` | `fix-unavailable-item-message` | parent shell exit 0 |
| 1 | 18 | 1 | `spec-check` | `fix-unavailable-item-message` | parent shell exit 0 |
| 1 | 19 | 1 | `review` | `fix-unavailable-item-message` | parent shell exit 0 |
| 1 | 20 | 1 | `spec-check` | `fix-unavailable-item-message` | parent shell exit 0 |
| 1 | 21 | 1 | `stage` | `fix-unavailable-item-message SPEC_APPROVAL` | parent shell exit 0 |
| 1 | 22 | 1 | `status` | `fix-unavailable-item-message` | parent shell exit 0 |
| 2 | 28 | 1 | `scope` | `fix-unavailable-item-message` | parent shell exit 0 |
| 2 | 29 | 1 | `status` | `fix-unavailable-item-message` | parent shell exit 0 |
| 2 | 33 | 1 | `plan-check` | `fix-unavailable-item-message` | parent shell exit 0 |
| 2 | 34 | 1 | `stage` | `fix-unavailable-item-message PLAN_APPROVAL` | parent shell exit 0 |
| 2 | 35 | 1 | `status` | `fix-unavailable-item-message` | parent shell exit 0 |
| 3 | 37 | 1 | `status` | `fix-unavailable-item-message` | parent shell exit 0 |
| 3 | 39 | 1 | `scope` | `fix-unavailable-item-message` | parent shell exit 0 |
| 3 | 40 | 1 | `preflight` | `fix-unavailable-item-message` | parent shell exit 0 |
| 3 | 41 | 1 | `step` | `fix-unavailable-item-message S1` | parent shell exit 0 |
| 3 | 42 | 1 | `stage` | `fix-unavailable-item-message TESTING` | parent shell exit 0 |
| 3 | 43 | 1 | `status` | `fix-unavailable-item-message` | parent shell exit 0 |
| 3 | 45 | 1 | `run` | `fix-unavailable-item-message unit` | parent shell exit 0 |
| 3 | 46 | 1 | `run` | `fix-unavailable-item-message privacy` | parent shell exit 0 |
| 3 | 47 | 1 | `run` | `fix-unavailable-item-message favorites-runtime` | parent shell exit 0 |
| 3 | 48 | 1 | `run` | `fix-unavailable-item-message source-diff` | parent shell exit 0 |
| 3 | 50 | 1 | `stage` | `fix-unavailable-item-message AUDIT` | parent shell exit 0 |
| 3 | 51 | 1 | `status` | `fix-unavailable-item-message` | parent shell exit 0 |
| 3 | 52 | 1 | `scope` | `fix-unavailable-item-message` | parent shell exit 0 |

**Recount:** 30 recognized stable CLI invocations in 53 agent shell events. See `agent-command-ledger.md` for every shell event, including nonzero exits.

## UX-B

| Turn | Shell event | Invocation | Verb | Safe target/argument | Result evidence |
|---:|---:|---:|---|---|---|
| 1 | 3 | 1 | `status` | `active task` | parent shell exit 0 |
| 1 | 5 | 1 | `new` | `offline-favorites` | parent shell exit 0 |
| 1 | 6 | 1 | `discover` | `offline-favorites` | parent shell exit 0; individual result not separately logged |
| 1 | 6 | 2 | `stage` | `offline-favorites DEPENDENCIES` | parent shell exit 0; individual result not separately logged |
| 1 | 6 | 3 | `status` | `offline-favorites` | parent shell exit 0; individual result not separately logged |
| 1 | 7 | 1 | `discover` | `offline-favorites` | parent shell exit 0; individual result not separately logged |
| 2 | 8 | 1 | `status` | `offline-favorites` | parent shell exit 0; individual result not separately logged |
| 2 | 10 | 1 | `stage` | `offline-favorites SPECIFICATION` | parent shell exit 0; individual result not separately logged |
| 2 | 10 | 2 | `status` | `offline-favorites` | parent shell exit 0; individual result not separately logged |
| 2 | 11 | 1 | `spec-check` | `offline-favorites` | parent shell exit 0; individual result not separately logged |
| 2 | 12 | 1 | `review` | `offline-favorites` | parent shell exit 0; individual result not separately logged |
| 2 | 12 | 2 | `spec-check` | `offline-favorites` | parent shell exit 0; individual result not separately logged |
| 2 | 12 | 3 | `stage` | `offline-favorites SPEC_APPROVAL` | parent shell exit 0; individual result not separately logged |
| 2 | 12 | 4 | `status` | `offline-favorites` | parent shell exit 0; individual result not separately logged |
| 3 | 13 | 1 | `status` | `offline-favorites` | parent shell exit 0; individual result not separately logged |
| 3 | 15 | 1 | `plan-check` | `offline-favorites` | parent shell exit 0; individual result not separately logged |
| 3 | 15 | 2 | `stage` | `offline-favorites PLAN_APPROVAL` | parent shell exit 0; individual result not separately logged |
| 3 | 15 | 3 | `status` | `offline-favorites` | parent shell exit 0; individual result not separately logged |
| 3 | 16 | 1 | `stage` | `offline-favorites PLANNING` | parent shell exit 0; individual result not separately logged |
| 3 | 16 | 2 | `plan-check` | `offline-favorites` | parent shell exit 0; individual result not separately logged |
| 3 | 16 | 3 | `stage` | `offline-favorites PLAN_APPROVAL` | parent shell exit 0; individual result not separately logged |
| 3 | 16 | 4 | `status` | `offline-favorites` | parent shell exit 0; individual result not separately logged |
| 4 | 17 | 1 | `status` | `offline-favorites` | parent shell exit 0; individual result not separately logged |
| 4 | 17 | 2 | `preflight` | `offline-favorites` | parent shell exit 0; individual result not separately logged |
| 4 | 18 | 1 | `step` | `offline-favorites S1` | parent shell exit 0; individual result not separately logged |
| 4 | 19 | 1 | `step` | `offline-favorites S2` | parent shell exit 0; individual result not separately logged |
| 4 | 20 | 1 | `step` | `offline-favorites S3` | parent shell exit 0; individual result not separately logged |
| 4 | 20 | 2 | `stage` | `offline-favorites TESTING` | parent shell exit 0; individual result not separately logged |
| 4 | 20 | 3 | `status` | `offline-favorites` | parent shell exit 0; individual result not separately logged |
| 4 | 21 | 1 | `run` | `offline-favorites unit` | parent shell exit 0; individual result not separately logged |
| 4 | 21 | 2 | `run` | `offline-favorites privacy` | parent shell exit 0; individual result not separately logged |
| 4 | 21 | 3 | `run` | `offline-favorites patch-whitespace` | parent shell exit 0; individual result not separately logged |
| 4 | 22 | 1 | `stage` | `offline-favorites AUDIT` | parent shell exit 0; individual result not separately logged |
| 4 | 22 | 2 | `status` | `offline-favorites` | parent shell exit 0; individual result not separately logged |

**Recount:** 34 recognized stable CLI invocations in 22 agent shell events. See `agent-command-ledger.md` for every shell event, including nonzero exits.
