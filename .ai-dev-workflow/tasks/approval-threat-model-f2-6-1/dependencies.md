# Dependencies: F2.6.1 — Workflow and approval threat model

| ID | Type | Class | Gate | Owner | Summary |
|----|------|-------|------|-------|---------|
| DEP-1 | decision | Verified | | Owner | Current instruction explicitly authorizes F2.6.1 security preparation; the approved roadmap lists no direct predecessor. |
| DEP-2 | data | Verified | | Project | The original UX-B authorization incident and TD-19 provide a concrete approval-authenticity case; owner acceptance preserves the original violation. |
| DEP-3 | security | Verified | | Project | Risk register S-01–S-12, TD-19, TD-25, TD-29 and TD-30 define existing controls and known residual limits. |
| DEP-4 | other | Non-blocking | | Feature owners | F2.3.1–F2.3.3 and F2.6.3 are future mechanisms/tests; this document must not claim them implemented. |
| DEP-5 | environment | Verified | | Project | Local-first, agent-independent operation on Python 3.9/3.13 and Linux/macOS/Windows bounds the proposed remedies. |
| DEP-6 | third-party | Not applicable | | | No external service, paid account or live credential is required for a document and synthetic verification scenarios. |

## Details

### Evidence and scope

F2.6.1 is a Phase 2 threat-model document (assets, actors, entry points, prevented versus detected). No Phase 1 completion or F2.3 implementation gate is listed as a direct predecessor. The original UX-B pilot showed that the stable engine can record an internally consistent spec/plan approval snapshot from an **unsent** text draft. The later genuine owner acceptance of F-4 preserves the event as a historical violation; it is not retrospective authorization. Use only sanitized, source-attributed facts from that evidence, not private session traces or local machine paths.

The current engine's hash-bound approved snapshots detect document modification. They do not authenticate the human origin of caller-supplied approval evidence. An agent and local process can act with user-level permissions. The document must label controls as prevention, detection or reduction within a stated attacker model; it cannot describe A1 user CLI metadata or agent-accessible signing keys as independently human-authenticated. The Phase 2 roadmap lists F2.3.1 before F2.3.2/F2.3.3 and F2.6.3 after E2.3–E2.6; those tasks need separate specifications and approvals.

### Publication and privacy

A future approved implementation may place the threat model at `docs/security.md` as the Phase 2 roadmap proposes. The existing `MUR_Review/TD-19/threat-model-candidate.md` is background research, not an approved security policy or proof of an implemented control. The final document should use synthetic examples, cite current code and tests, preserve F-9's pattern-scanner limit, and avoid credentials, private paths or unverified claims.
