# Audit: F2.7.1 — Engineering record store

**Review independence:** subagent
**Reviewer:** Independent Codex engineering store reviewer.
**Reviewed scope:** Approved scope, D-021 records, concurrency and expected revisions, path and durability boundary, migration and rollback tests.

| ID | Severity | Dimension | Finding | Location | Disposition | Notes |
|----|----------|-----------|---------|----------|-------------|-------|
| F-1 | Important | Reliability | Initial implementation did not sync the parent of newly created directories before descending. | engineering_io.py | Fixed | Ancestor fsync runs on create and on retries. POSIX regression distinguishes failure before replacement from post-replacement uncertainty. |
| F-2 | Important | Privacy | Backup exclusion originally checked the manifest alone. | engineering_migrate.py | Fixed | Verify the manifest and every planned payload are ignored before writing. Targeted regression verifies no backup or data changes on refusal. |
| F-3 | Important | Compatibility | An earlier Windows CI job showed lock waiters could prevent the cooperating writer from releasing its lock. | store/lock.py | Fixed | Windows waiters avoid unnecessary reads of a held lock. Exclusive creation, owner-token checks and POSIX behavior remain. Focused reviewer GO at fde3dd8; exact CI is tracked separately. |

Initial review NO-GO. Focused independent re-review of both changes at `a7683786be3d6581cc695254f961a6e87c6a0bf4` returned GO in the reviewed scope. Per-file durability is bounded by the platform, multiple file writes are not transactional, and uncoordinated writers remain outside the guarantee.

The fde3dd8 Windows run passed the engineering allocation regression but failed the historic synthetic stale-recovery test on both Python versions. The final corrective commit `3924cc0` explicitly injects permission to probe in that synthetic test as well as the existing token-specific proof. Both assertions are preserved. The separate Windows waiter test exercises the production no-probe path. Independent focused recheck returned GO.

## Focused integration review

Combined source `b9d12be245f2cb10dfa2a49e140438bc1f35f90a`, fingerprint `13b0fe4274fcbd8cf931be311261ba6285809b0528e531048d9bbb3e2f1fe14e`, passed [GitHub CI](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47138107989) 7/7. The focused independent integration review returned GO. The reviewed source was fast-forwarded into `phase-1/foundations` after verifying the unchanged expected base `44a980faa94ca894922c9977e6c9953a154b144e`.
