# Dependencies: F2.3.1 — Approval Channel and Identity

The approved Phase 2 roadmap lists E1.0 as the direct feature dependency. Later receipts and trust policy are downstream.

| ID | Type | Class | Gate | Owner | Summary |
|----|------|-------|------|-------|---------|
| DEP-1 | backend | Verified | — | Phase 1 | Existing approval API, snapshots, hash checks and F1.0.5 state reliability exist at source commit `060b54b`. |
| DEP-2 | security | Verified | — | Repository | TD-19 and the preserved UX-B incident distinguish artifact integrity from genuine human authorization. |
| DEP-3 | decision | Non-blocking | — | Product roadmap | Phase 2 E2.3 proposes A0–A3; D-008 remains Proposed. This draft defines only a bounded A0/A1 contract for separate owner review. |
| DEP-4 | platform | Verified | — | Repository | Python 3.9, Linux, macOS, Windows, offline use and agent-independent API are existing constraints. |

## Details

### DEP-1 — Existing engine

**Why it matters:** F2.3.1 must extend the current approval record rather than create another approval store.  
**Evidence:** `aidw.api.approve`, `aidw.core.gates.approval_status`, CLI and approval tests at `060b54b`; E1.0 is the direct roadmap dependency.  
**Resolution:** Preserve existing spec/plan snapshot and hash semantics. The installed v1.0.1 manager remains separate.

### DEP-2 — Authorization failure

**Why it matters:** The original UX-B execution had a matching hash and chronological record but no genuine sent owner approval.  
**Evidence:** F1.7.1 historical Critical/Accepted F-4, TD-19 and the bounded threat-model candidate.  
**Resolution:** Require honest channel labels and negative tests. A1 metadata alone cannot establish independently verified human identity.

### DEP-3 — Trust roadmap

**Why it matters:** Later F2.3.2 and F2.3.3 need an accurate channel contract.  
**Evidence:** Phase 2 E2.3 and Target Architecture §4.6 propose A0, A1, A2 and A3; D-008 remains Proposed rather than an accepted identity policy.  
**Resolution:** The proposed specification asks the owner to approve only the bounded A0/A1 contract. A0 stays the compatibility default; A1 shows exact artifact version, hash and change review while stating the operator is unverified. No signed receipt, hardware claim or minimum level is approved or implemented by preparing this draft.

### DEP-4 — Platform and usability

**Why it matters:** The approval review should work locally and should not add prompts to unrelated A0 projects.  
**Evidence:** Existing CLI/API support and D-045.  
**Resolution:** Standard-library-only, deterministic behavior; concise identity and decision context with full diff available and material risks visible.

## Non-dependencies

F2.1.1 gate table, F2.7.1 record store and F2.6.1 threat model may proceed independently. F2.3.2, F2.3.3 and F2.6.3 are downstream. No release, installation or real-record migration is implied.

## F2.6.1 review evidence

D-046 sequences the threat model review before planning F2.3.1. A focused independent recheck gave GO on the threat-model document at `df308d5df0182f13daa481b2e26327191451b6ff`, including A1 unverified attribution, TD-19, and alternatives. This satisfies the planning review dependency. It does not integrate the threat-model candidate or approve implementation of F2.3.1.
