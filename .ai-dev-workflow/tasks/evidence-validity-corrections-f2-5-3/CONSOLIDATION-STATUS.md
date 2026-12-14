# Corrected candidate: status for consolidation (2026-12-11)

**Open.** The original Claude candidate is `ed8ec7ac40e3c59bffce91dc5310bea76339c4a6`. Both original candidates are preserved in the ancestry of the local consolidation checkpoint. Final verification and integration into the development branch remain pending.

## Done
S1 to S9 (engine-recorded as done) and S11 (independent delta review, `audit.md`; material findings fixed).

The pinned export validated the local task records. The full unit suite and final privacy passed on the same source fingerprint. The SC-1 through SC-6 reconciliation below retains the original scenario measurements.

## Pending, honestly
| Item | Why pending |
|------|-------------|
| S10 as engine-recorded supplemental results | Earlier focused runs remain external evidence. The owner authorized reuse of valid evidence and confirmed the full unit and privacy commands. No supplemental invocation was newly run. |
| S12 | Hosted verification remains pending. |
| Hosted CI (7 jobs) | Pending owner authorization and a publication ref that excludes the private path in historical candidate evidence. |
| `verification.md` acceptance matrix, `report.md`, close | Cannot be honestly completed without the engine-recorded results above. |
| R-16 | Cosmetic notes remain deferred. The R-9 through R-15 consolidation dispositions are recorded in the audit. |
| Remaining F2.6.3 | TD-40 evidence is retained. The approved remaining work is implemented in `688559b`; its S5 verification remains open. |

## Local trust and execution

The owner's trust confirmation for the two configured full commands is in force. The local unit run and privacy result are engine-recorded in both recovery tasks from shared executions.

The owner authorized one fresh full unit run after the competing workload clears and approved retaining the 2,700-second unit timeout in the verification candidate. The trusted command is unchanged.

Final privacy passed on `c08f09b563c88d90abb7e6847ca9a9e117dcca31`. Shared run `321215b000e7ab6f` scanned 839 files in 1.5 seconds with no findings. After the owner authorized stopping the ten identified orphaned workers, those workers exited and the host was 91% idle in the second sample. The unit suite passed on `ac2b56ff82a2c7d3a91ac1648a9bc8272464d721`. Shared run `896b7ecd438585ad` covered 1,058 tests with ten skips in 1,269.3 engine-recorded seconds. Both checks are current for source fingerprint `03d80e7fce1f3ee4055e29128e064d8acc6303254f082063ccef0d96807fe804`.

The original unit run `d1ff55cc4b2544eb` remains blocked at 1,800 seconds. The one authorized retry `d9f961d82691b27a` completed in 2,549.4 engine-recorded seconds with 1,058 tests, three failures, seven errors and ten skips. The retry exposed stale test fixtures and assertions, which were aligned with the approved behavior. All ten affected cases then passed in focused runs (62.075 s and 0.013 s). The original gate transcript fingerprint and approved CLI golden remained identical. The 1,800-second configuration was restored after the one-time retry. The 1,058 distinct tests represent an increase of 86 over the earlier passing 972-test suite. Ten CPU-bound workers from a separate Git working tree overlapped both attempts. The retry progressed and completed, and the available timing data cannot attribute the original timeout to an individual test, lock or subprocess.

## Integration notes
- Shared with the Codex lane: `api.py`, `core/gates.py` (freshness, scope, shared-context and declaration functions and
  new guard functions only) and `docs/usage.md` (one short added section). A conflict is reported, never resolved by
  widening scope. Protected files (trust, process runner, `core/generic_approvals.py`, `state.json` schema) are unchanged.
- Codex candidate 9e0e7a83b41a5a72e6b5a49158aa47539648b410 was not touched.
- Behavior changes to expect: scope approvals without a command binding are not honored until re-approved (conservative);
  `table_problems` and the timeout advisory print warnings only.

## Consolidated local evidence

The scenario sequence below is saved baseline → earlier candidate → current pinned engine. SC-6 compares the two procedures in the current scenario.

| Scenario | Measure | Recorded figures |
|---|---|---|
| SC-1 | Unit runs / stage cycles / rows reauthored | 4 / 1 / 4 → 3 / 0 / 1 → 3 / 0 / 1 |
| SC-2 | Reruns after documentation / source edit | 5 / 5 → 1 / 3 → 1 / 3 |
| SC-3 | Unit runs to record evidence for three tasks | 3 → 1 → 1 |
| SC-4 | Runs after merge / cycles / rows reauthored | 4 / 1 / 4 → 2 / 0 / 1 → 2 / 0 / 1 |
| SC-5 | 4 set scopes, cold approval / status (s) | 2.103 / 4.258 → 0.106 / 0.131 → 0.166 / 0.215 |
| SC-5 | 4 set scopes, warm approval / status (s) | 2.092 / 4.212 → 0.105 / 0.128 → 0.168 / 0.218 |
| SC-5 | 64 single scopes, cold approval / status (s) | 4.717 / 9.547 → 0.144 / 0.173 → 0.213 / 0.253 |
| SC-5 | 64 single scopes, warm approval / status (s) | 4.718 / 9.479 → 0.144 / 0.175 → 0.217 / 0.265 |
| SC-6 | Synthetic full runs before / after ordering, targeted runs | 6 / 2, 3 targeted |

Artifact: `measurements/after-candidate-688559b.json`, SHA-256 `e82371cf5e6cea1288ded217d51469188d12b783fe6c3b5c0c335c69514072a3`.

The saved baseline SC-5 artifact reports warm medians of 2.092 and 4.718 s for approval, and 4.212 and 9.479 s for status. The closed report quotes 2.087, 4.678, 4.208 and 9.395 s, respectively. For this comparison the saved measurements are the source. The current maximum warm median is 0.265 s against the scenario's 1.000 s objective.

SC-1 removed the fourth full unit run previously used for table repair. SC-6 replaces two of the remaining three full unit runs by using targeted checks during implementation and one full unit run at the end. It also defers privacy to one distinct full run. The SC-6 fixture moved from six full runs to two full runs and three targeted stubs, for five invocations overall. Required evidence was still outstanding after the targeted runs and was fresh at AUDIT after the full checks. The projected gross unit saving of 1,462.6 seconds is two avoided full unit runs at 731.3 historical seconds each. It excludes targeted costs and the two avoided privacy scans. The artifact keeps actual engine-recorded durations separate, including the original blocked unit execution counted once under its origin task. AI consumption was not measured.

Bundle 2 verification guidance should omit a final targeted run when the full suite immediately follows, covers the same behavior, and no intervening decision requires the targeted result.
