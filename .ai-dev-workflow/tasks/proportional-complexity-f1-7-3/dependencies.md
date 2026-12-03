# Dependencies: F1.7.3 — Proportional complexity review and usability register

| ID | Type | Class | Gate | Owner | Summary |
|----|------|-------|------|-------|---------|
| DEP-1 | decision | Verified | — | Product owner | PHASE_01 F1.7.3 and AC-12, PRODUCT_EXPERIENCE §§1, 5, 7 and 10, and accepted D-042 and D-045 define the scope. |
| DEP-2 | environment | Verified | — | Feature owner | Project config selects the existing spec-kit template and rules; phase completion evidence belongs in the existing owner-reviewed PROGRESS.md process. |
| DEP-3 | data | Verified | — | F1.7.1 baseline owner | Owner-accepted, independently reviewed UX-A plus valid replacement UX-B baseline is captured and preserved in `evidence/f171-baseline-final.zip`; provenance and scope review are in `evidence/f171-baseline-reference.md`. Original unauthorized UX-B remains excluded. This verifies the data dependency, not production integration authorization. |
| DEP-4 | other | Not applicable | — | Feature owner | No UI assets, API contracts, migrations, platform or third-party integrations are needed. |

## Details

DEP-3 protects measurement sequencing. The existing roadmap dependency on F1.0.5 stands; baseline capture did not block this specification, its plan, or approved candidate implementation and verification inside the isolated F1.7.3 clone. F1.7.1 ran in its separately pinned environment, which remained unchanged by the candidate.

The installed stable engine supports a `completion` dependency gate but has no integration gate. DEP-3 kept task closure blocked until the baseline evidence was cited and verified. The controlled integration owner still separately holds every merge or rollout of the candidate until source reconciliation, integrated-source verification and separate production authorization are complete. Updating DEP-3 to `Verified` is a task-record procedure for the data dependency, not a claim that integration occurred.

### 2026-12-01 resolution evidence

The owner explicitly accepted the bounded valid UX-A and prospectively approved replacement UX-B baseline, including its measured/estimated/unavailable labels and fixture, runtime and read-isolation limits. F1.7.1 then closed through the stable workflow as `Partially Completed` because F-1 Important/Accepted and F-4 Critical/Accepted remain visible. The approved F1.7.3 requirement asks for captured, preserved and verified baseline evidence, not a particular F1.7.1 formal outcome. An independent final reviewer confirmed the valid pair, genuine replacement approvals, preserved original unauthorized attempt, official checks and honest limitations. The byte-verified 30-file parent record archive and its SHA-256 are recorded in `evidence/f171-baseline-reference.md`. The pinned pre-change template/configuration/rules were not overwritten by this candidate's isolated edits.

This resolution does not close F1.7.3 or release the separate integration hold. Before any production merge, review the exact integrated diff, checks and current target branch, then obtain the applicable owner authorization.

## Dogfooding observation — not an F1.7.3 requirement

After F1.0.5 closed, a roadmap-document update made the stable engine report its historical `unit` and `privacy` entries as stale for the current tree. Those entries remain evidence for the earlier source fingerprint; the successful CI run on the closure commit supplies current-tree evidence. The wording can confuse historical validity with current evidence freshness. Consider recording this in the existing usability register or a separately approved follow-up; do not edit F1.0.5 history or expand F1.7.3 to change fingerprint semantics.
