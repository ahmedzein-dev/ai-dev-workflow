# Final Report: Evidence v2 (F2.5.1)

## 1. Overall Status

**Status:** Completed

Every approved requirement, edge case and acceptance criterion is implemented and verified; the golden diff was approved by the owner before verification; the full suite, Ruff, Mypy and the privacy scan pass on the final code and CI is 7/7 on the candidate (run 48550569135 on 77a0719). Minor limits are listed below and were not hidden.

## 2. What Was Implemented

- `environment` on every result whose process started, captured once before execution (HEAD, OS, engine Python, and the tool versions the project declares, as `declared`, `constraint` or `unavailable` with `basis: project-configuration`; nothing is probed or observed).
- The runner's `output_sha256`, `output_bytes` and `output_truncated`, copied and never recomputed.
- `run --keep-log` (off by default): a redacted, bounded log outside the project under the account home, validated on its exact final bytes, written exclusively, with its own digests and an `incomplete` flag; 20 logs kept per project across tasks and writers under one lock; POSIX owner-only modes, Windows permissions verified by test.
- TD-39: `step` warns when a step is credited with no files only because an earlier step mark already took the changes.
- New: `core/environment.py`, `store/metadata.py`, `store/logs.py`; changed: `api.py`, `cli/main.py`, `cli/commands.py`, docs (usage, security, configuration), CHANGELOG, help golden (only `--keep-log`), `tests/test_evidence_v2.py`.

## 3. Specification Compliance

All AC-1 to AC-13, EC-1 to EC-21 and Done-when items are Passed. Deviations: (a) `tests/test_api.py` normalization ignores `environment.head` (AC-11 expected no change to existing tests; the compared repositories have different commit ids by construction); (b) the three planned test files were consolidated into `test_evidence_v2.py` (accepted by the owner).

## 4. Testing Results

`unit` and `privacy` passed on the final code (fingerprint b826e0fb33); Ruff and Mypy clean; CI 7/7 on 77a0719 including Windows 3.9 and 3.13, where the per-principal permission test ran. Five mutation checks were each caught. The first CI run (48acb88) failed two Windows tests, a CRLF assumption and the `OWNER RIGHTS` principal in the permission test; both were test faults fixed in 77a0719. Not covered: an end-to-end `--baseline` run (guarded in code only).

## 5. Code Audit

An independent subagent review found 12 items: F-1 (retention could leave 21 logs), F-3 (secret-like tool name) and F-8 (weak pre-execution test) were Important and, with F-2, F-4 to F-7, were fixed and re-tested. F-9 to F-12 (Minor) are deferred: silent `--keep-log` on non-applicable runs, an unreferenced log when a run is refused afterwards, no production ACL check on Windows, and an unrecorded environment for pathological JSON.

## 6. Edge Cases and Regression Risks

Fields are additive; freshness, fingerprints and older state are unchanged and tested. Versions are declared or constraints from project files, never proof of what executed; `unavailable` is never evidence of equivalence (F2.5.3 owns validity). Windows relies on the profile directory's access list.

## 7. Pending Dependencies

None — nothing is pending. Mandatory under F2.6.3 and unchanged: TD-48, TD-49 and the audit-disposition improvement (this task again needed a wrong-vocabulary disposition fixed at the stage gate).

## 8. Next Actions

Integrate F2.5.1 into `phase-1/foundations` locally (unpushed), update the roadmap records, then F2.5.3 may start. No release, tag or installed-engine replacement.
