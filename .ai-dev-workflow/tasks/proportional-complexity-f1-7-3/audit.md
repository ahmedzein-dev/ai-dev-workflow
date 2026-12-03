# Audit: F1.7.3 — Proportional complexity review and usability register

**Review independence:** subagent  
**Reviewer:** Codex independent audit agent.  
**Reviewed scope:** Approved spec and plan with their snapshots; task state, dependencies and verification; `docs/usage.md` and `.ai-dev-workflow/templates/spec-kit.md`; configured checks and disposable template-validation evidence. Final candidate source fingerprint: `6fb88dfdc45a9edac8f4c20f93a13a52c2acee422317360902290303f510e5de`. The review did not cover integration or rollout.

## Dimensions

- **A. Specification compliance:** The prose prompt, phase-review guidance and existing-register method satisfy the candidate portions of FR-1 through FR-3. AC-4, EC-5 and DW-3 remain Blocked on independent F1.7.1 baseline evidence.
- **B. Architecture compliance:** The existing template selection and spec validation remain in use. No engine API, gate or second register was added.
- **C. Code quality:** The source diff is limited to seven template prose lines and 22 usage-guide lines; no unrelated refactor was found.
- **D. Security and privacy:** Latest official privacy check scanned 234 files with no findings. Two prior `command` fields had five machine-specific path arguments sanitized with `<REDACTED_LOCAL_PATH>`; these strings are not the original executed commands. A private mode-0600 backup preserves the original local record, and the independent reviewer confirmed all other parsed fields, approval history and first nine check entries were unchanged.
- **E. Edge cases:** The test-only review covers unchanged interaction, significant internal architecture, unavailable essential evidence, an empty register after simulated correction and an open blocker. The example is expressly not actual UX-A/UX-B evidence.
- **F. Regression risk:** Four new spec fixtures copied the updated prompt and passed mandatory validation. A representative pre-existing spec retained its validation result apart from the expected template-change notice.
- **G. Test adequacy:** Final official unit check passed 243/243; template compatibility passed; latest privacy check passed. Earlier failed attempts remain recorded and are explained in `verification.md`.
- **H. Scope compliance:** The candidate is isolated. No baseline input, roadmap record, stable installation, published release or production branch changed. DEP-3 remains Blocking for integration, rollout and every closure outcome pending baseline review.
- **I. Reliability and performance:** The change is documentation and template prose only; no runtime or network path changed. The temporary test-fixture isolation issue was resolved without weakening tests; the task was resumed in TESTING after its temporary official pause and then advanced to AUDIT.

## Project standards checklist

The independent reviewer confirmed the approved spec/plan SHA-256 fingerprints and snapshots, the standing roadmap-record policy, prospective behavior for new specs, preserved human approvals and mandatory security/verification, local-first operation, and the current dependency hold. `workflow.py check` reports records consistent with the expected warning that the candidate template differs from the template captured when the task began. `git diff --check` passed.

## Findings

| ID | Severity | Dimension | Finding | Location | Disposition | Notes |
|----|----------|-----------|---------|----------|-------------|-------|
| F-1 | Minor | D, G | “Synthetic measured” could suggest that illustrative reply counts were observed UX-A evidence. | `verification.md`, test-only phase-review table and register snapshot | Fixed | Independently re-verified. Both references now say the counts are illustrative simulations, not observed UX-A results or real baseline evidence. Privacy and record-integrity checks passed after the correction. |

## Remediation log and verdict

The final read-only recheck confirmed F-1 Fixed, unchanged approved hashes, and the latest successful privacy scan. The independent verdict is **GO for the isolated candidate**, with no open code or document finding. This verdict does not satisfy DEP-3 or authorize integration, rollout or closure. AC-4, EC-5 and DW-3 remain Blocked until the F1.7.1 UX-A and UX-B baseline evidence is captured, preserved and verified.

## 2026-12-01 baseline evidence update — integration still held

The previous paragraph records the independent candidate verdict **at its 2026-11-25 review point**. Subsequently, the owner accepted the bounded valid UX-A and prospectively authorized replacement UX-B baseline. F1.7.1 closed locally as `Partially Completed` with F-1 Important/Accepted and F-4 Critical/Accepted; its original unauthorized UX-B records remain preserved and excluded, and TD-19 remains unresolved. An independent final reviewer confirmed the bounded baseline, genuine replacement approvals, current checks and permitted outcome.

The 30-file final parent task-record archive `evidence/f171-baseline-final.zip` has SHA-256 `599cc361ee056be508c186d7eb3ba2059b9598183f753bc2b2105e68caf61d61`. Every archived file byte-matched the source at packaging; the parent records passed a 255-file privacy scan before packaging. `evidence/f171-baseline-reference.md` records key document hashes, pinned pre-change inputs, owner acceptance, reviewer conclusions and comparability limits. The candidate template remained in a separate clone; its source hash differs intentionally from the baseline's pinned template hash. No observed contamination was found, while shared-host read isolation remains a disclosed limitation.

The approved F1.7.3 specification and plan require a captured, preserved, independently verified baseline, **not** a `Completed` parent outcome. DEP-3 was therefore changed from Blocking to Verified as a **data dependency** with that durable evidence reference. AC-4, EC-5 and DW-3 now cite the evidence. The official privacy check was refreshed after adding these records; it scanned 236 files with zero findings at unchanged candidate source fingerprint `6fb88dfdc4`. The existing template-change warning remains expected and documented.

This update does not claim that the isolated candidate has been merged, that integrated-source tests or an independent integrated-diff audit have passed, or that production rollout is authorized. The integration owner still holds every merge and rollout for current-target reconciliation, exact-source verification and a separate owner decision.

The original audit finding F-1 used the prose phrase “Fixed and independently re-verified” in the structured Disposition cell. The installed stable parser accepts only the literal `Fixed` there; that qualifier has been retained in Notes without changing the finding, evidence or historical verdict. This is a record-format correction, not an added audit conclusion.

## Isolated integration rehearsal — no production merge

**Later independent review:** A separate read-only reviewer returned GO for the isolated rehearsal/source reconciliation, confirming identical two-file changes and code fingerprint, the complete accepted F1.7.1 archive, and justified DEP-3 resolution. This does not cover exact candidate CI or authorize production integration. See `evidence/independent-integration-review.md`.

After DEP-3 became Verified, a separate local clone from current development commit `060b54b6769509350a801bd9aa8434362b600c00` received only the two reviewed candidate source-file edits. The rehearsal and isolated candidate have the **identical full code fingerprint** `6fb88dfdc45a9edac8f4c20f93a13a52c2acee422317360902290303f510e5de`; both edited files matched byte-for-byte. The rehearsal passed 243/243 local Python 3.13.2 tests, Ruff 0.17.6, Mypy 1.20.2, a 225-file zero-finding privacy scan and `git diff --check`. Exact commands, file hashes and limits are in `evidence/integration-rehearsal.md`. The previously independent candidate audit reviewed those same source bytes, but no fresh independent audit of integration mechanics or cross-platform CI ran on an uncommitted rehearsal. Do not attribute the earlier seven-job CI run on the base commit to this candidate. No production integration, commit or push occurred.

**Combined integration review:** A separate independent reviewer gave GO on commit `5b32250f1174d801582d06b5e067ab6b4d365286`, fingerprint `ab28b861238ecf249125be7fc09148faccb42af5911093fa04c202d178225b25`, conditional on exact CI and unchanged base. The two F1.7.3 files are byte-identical to the independently reviewed isolated source. The reviewer confirmed DEP-3, the preserved archive checksum and cited baseline record hashes. The owner recorded conditional production integration and formal closure authorization in state via the official engine.
