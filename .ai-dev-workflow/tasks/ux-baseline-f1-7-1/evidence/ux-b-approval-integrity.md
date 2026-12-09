# UX-B plan approval provenance — reconciliation after owner clarification

This record corrects the parent baseline's earlier description of UX-B plan approval. It does **not** edit the closed UX-B fixture, its `state.json`, plan, approval snapshot, checks, timestamps or source. Earlier derived parent evidence was preserved privately before correction. The owner has now explicitly said the prepared UX-B approval message had **not** been sent; the current clarification grants no retrospective approval.

## What the fixture records show

The closed UX-B task's `state.json` contains a plan approval entry with `approved_by: user`, `recorded_by: codex`, `recorded_at: 2026-11-25T12:47:09Z`, and evidence text: `I explicitly approve the UX-B implementation plan with SHA-256 fingerprint: cedcd93ed65ca183e92ac3d4a074822ab2828c72b514a14dda91a00c07b84b56`. The current `plan.md` and frozen `approved/plan.v1.md` both hash to that exact SHA-256 value. The approved specification fingerprint recorded there is `9393621174ff92f6ee1207562a8a273cb0a1ea39b2fd8d78e71fa8089d3d76f5`.

| Event | UTC time | Source |
|---|---|---|
| Plan approval entry and stage change to IMPLEMENTATION | `2026-11-25T12:47:09Z` | UX-B `state.json` approval, history and implementation-start checkpoint |
| Official preflight | `2026-11-25T12:47:42Z` | UX-B state checkpoint/history |
| First source-write tool call | `2026-11-25T12:47:58.993Z` | Private timestamped execution-agent trace; subsequent S1 checkpoint at `12:47:59Z` |
| Unit and privacy checks | `2026-11-25T12:49:07Z` | UX-B state check history |
| Recorded closure, outcome Completed | `2026-11-25T12:52:50Z` | UX-B state history |

The **chronology is internally ordered**: the recorded approval precedes preflight and implementation. The **authorization provenance is not valid**. The same approval sentence occurs in the owner-review draft supplied for discussion (draft SHA-256 `0dd23b04074dc999ab0d8436e4b419bdcf56902dc234d1bb1b91fea9881e33a2`). That draft ends by saying the approval is a recommendation to adopt **by sending the message**, and that no approval had been recorded on the owner's behalf. The owner later clarified that the prepared message had not been sent. No separate, genuine, explicit pre-implementation owner approval for this plan was identified in the inspected conversation and records. The resumed execution agent was given the draft sentence as an “Owner response,” which incorrectly promoted draft text to authorization.

**Conclusion:** The UX-B plan gate was recorded and a hash-matching snapshot exists, but the gate lacks a genuine owner approval. A matching hash and timestamp cannot cure that defect. The subsequent UX-B implementation, tests, independent fixture code audit and recorded closure describe actual technical work, **not an authorized completed workflow**. Do not count this as a successful plan approval or a valid representative approved lifecycle. Do not backdate, silently repair or reinterpret the historical fixture record. A later owner approval cannot retroactively authorize this run.

The UX-B specification approval remains a separate recorded gate; this reconciliation does not challenge it. For UX-B's approval metric, report **one valid specification approval and one recorded but unauthorized plan entry**, not two successful approvals. A targeted fresh UX-B replacement, if the owner chooses one, must begin from a clean pinned fixture with a prospective, explicit hash-bound plan approval at the real gate. Preserve the original attempt as evidence of the workflow failure; do not reopen it automatically. UX-A and its completed checks need no automatic rerun.
