# Dependencies: F1.7.2 — One clear next action and progressive disclosure

| ID | Type | Class | Gate | Owner | Summary |
|----|------|-------|------|-------|---------|
| DEP-1 | data | Verified | — | F1.7.1 task owner | The bounded UX-A and prospectively approved replacement UX-B baseline was accepted, independently reviewed and formally disposed as Partially Completed; this does not demonstrate improvement |
| DEP-2 | decision | Verified | implementation | Product owner | Owner explicitly approved plan SHA-256 1c7ef87ae845ad7e6e9a414f990282d9507c0a7be3ad095bdb4ddc90030de07f; the official manager recorded it |
| DEP-3 | decision | Non-blocking | — | Product owner | Review any proposed golden-output changes explicitly before those fixture files are changed |
| DEP-4 | environment | Verified | — | Workflow operator | Stable v1.0.1 manager and clean source checkout at 060b54b6769509350a801bd9aa8434362b600c00 |
| DEP-5 | ui | Not applicable | — | — | This feature changes CLI and agent-hook text, with no graphical design assets |
| DEP-6 | backend | Not applicable | — | — | Existing local engine and task records supply the content; no backend API is involved |

## Details

### DEP-1 — Baseline prerequisite

Roadmap Phase 1 lists F1.7.1 as F1.7.2's dependency. The owner explicitly accepted the independently reviewed bounded valid UX-A and prospectively authorized replacement UX-B baseline, excluded the original unauthorized UX-B attempt, and accepted historical F-4 as Critical/Accepted without resolving TD-19. An independent final review found the bounded acceptance matrix satisfied. The official manager closed F1.7.1 locally as **Partially Completed**; the approved F1.7.2 requirement asks for verified baseline evidence and formal disposition, not a Completed outcome. The complete preserved final records are in `evidence/f171-baseline-final.zip` (SHA-256 `599cc361ee056be508c186d7eb3ba2059b9598183f753bc2b2105e68caf61d61`); the concise provenance is `evidence/f171-baseline-reference.md`. This resolves the data dependency only. It does not approve the F1.7.2 plan or implementation, prove productivity improvement, validate a full repository, or remove representativeness and read-isolation limits. This task does not edit F1.7.1 records.

### DEP-2 — Normal approval gates

The owner explicitly approved the exact implementation plan fingerprint 1c7ef87ae845ad7e6e9a414f990282d9507c0a7be3ad095bdb4ddc90030de07f in the current instruction. Codex recorded that genuine approval through the stable manager, which froze approved/plan.v1.md. Preflight remains required before implementation. This row records the new authorization; it does not reinterpret earlier general continuation instructions as approval.

### DEP-3 — Golden-output review

Phase 1 says golden outputs change only by approval. The implementation plan should identify the exact affected fixtures. Before changing a golden file, present a reviewed expected-output diff and obtain an explicit owner decision for that diff; record it in the task. Existing security or behavior pins should not be rewritten to conceal regressions. This is a conditional dependency because the output diff does not exist at specification time.

### DEP-4 — Source and manager

The source checkout was clean at the requested commit before cloning. The independent `formal-f172` clone was created from that commit. The task is managed by the separately installed v1.0.1 engine under `~/.agents/skills/ai-dev-workflow/`, not by the development copy. Reverify pins at preflight.

### DEP-5 and DEP-6 — External contracts

No design or service handoff is needed. The existing CLI, engine API, task records, Claude hook contract, templates and golden tests provide the relevant contracts.
