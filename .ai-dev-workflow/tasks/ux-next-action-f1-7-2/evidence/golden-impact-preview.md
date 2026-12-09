# F1.7.2 — golden impact preview before implementation

**Status:** Planning evidence, not a generated candidate output diff and not an approval request for changed golden bytes. No implementation plan has been approved, no feature code has changed, and no golden file has been edited. The exact changed output can only be captured from approved implementation code and reviewed before replacing an expected file.

| Existing pinned fixture | Current SHA-256 | Expected review question |
|---|---|---|
| `tests/golden/status-task.txt` | `4b9a5d5735060b09419a1d7ae1150cba85783af3405f369eba1b6fa02be9bda1` | Task-specific default should lead with one safe `Next:` and compact state, while `status --details` exposes the prior full fields. |
| `tests/golden/workflow-help.txt` | `87efe600f3d7897a0c1de78b2eda891133edef0ed8653d1c2f5713bb8c63dca0` | The new optional `status --details` flag is expected to change help text; all existing command names and arguments must remain. |
| `tests/golden/refusals.json` | `e67eaa6746fc2eaecff55c9231efcfadb7174e16c82060296b3b770b56065aab` | A safe action prefix may change stderr strings; exit codes, stdout, full original reasons and identical record bytes must remain. |
| `tests/golden/run-output-before-late-refusal.txt` | `586b7cc2601b1139cc94c85e8928204fb378e25e53d476967e0b8a20afe963d5` | If the late refusal gains a prefix, its direct exact-stderr assertion must be reviewed too. Preserve command execution, redacted output, stdout/stderr order and exit code; never regenerate this historical evidence merely to satisfy a test. |
| `tests/golden/status-list.txt` | `9b8c3de05412973cb870fd62414f00437c90e986e914c42607add5dd479b6b34` | Expected unchanged; task-list behavior is outside the presentation change. |

At the normal approved implementation step, generate **candidate** outputs into separate temporary files, compare byte-for-byte against these pins, give the owner the exact diff and reason, and record an explicit decision **before** any expected fixture is edited. Do not ask the owner to approve these hypothetical rows as though they were final bytes. Other golden changes require the same targeted review rather than blanket regeneration.
