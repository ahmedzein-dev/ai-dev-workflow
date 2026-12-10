# Dependencies: F2.3.2 Signed Approval Receipts (A2/A3)

| ID | Type | Class | Gate | Owner | Summary |
|----|------|-------|------|-------|---------|
| DEP-1 | security | Verified | | Integration lane | F2.3.1 is closed. The approval model and F2.6.1 threat model are available at the pinned baseline. |
| DEP-2 | platform | Verified | | Claude lane | F2.5.2 C5 is integrated at f53f118. The contained runner accepts text input and provides structured termination and output status. Exact candidate CI 48465459531, 7/7, is recorded in PROGRESS.md. |
| DEP-3 | decision | Non-blocking | | Owner | The custody profile is a completed proposal in the spec and is decided by approving or revising that spec. The normal spec gate holds implementation. |
| DEP-4 | environment | Blocking | completion | Owner and integrator | Demonstrate the protected verifier on a trusted CI boundary with synthetic keys and fixtures. Real production keys and trust enrollment are separate operator provisioning. |
| DEP-5 | platform | Non-blocking | | Owner and verification reviewer | A physical FIDO touch test needs a compatible owner-controlled device and OpenSSH. Until exercised, physical signing is Not Verified. A3 verification still requires real cryptographic fixtures and the no-presence refusal case. |

## Details

- DEP-1 sources are the F2.3.1 task, the approved F2.6.1 specification, and docs/security.md. Bundle 3 contracts and addenda are read from docs/bundle3-prep at 066afd8.
- DEP-2 is satisfied before planning. F2.6.2 acceptance and the F2.5.1/F2.5.3 implementation sequence are outside this task's hard dependencies.
- DEP-3 asks for the owner's decision as part of the exact spec approval. Enrollment, permissions and protected CI settings are requirements of the proposed design, not claims about existing infrastructure.
- DEP-4 is satisfied with evidence of the CI harness using a trusted verifier, a protected trust input, and data-only candidate checkout. Until demonstrated it blocks completion. F2.2.2 owns the reusable consumer workflow.
- DEP-5 records optional hardware availability. Test fixture custody and any device evidence must be documented independently of production keys.
