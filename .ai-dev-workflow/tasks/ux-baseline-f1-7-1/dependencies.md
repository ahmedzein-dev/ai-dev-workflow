# Dependencies: F1.7.1 — Reproducible UX-A and UX-B baseline

| ID | Type | Class | Gate | Owner | Summary |
|----|------|-------|------|-------|---------|
| DEP-1 | environment | Verified | — | Workflow operator | Installed stable manager, local release tag, source and template pins |
| DEP-2 | data | Verified | — | Workflow operator | Local historical task records support field-level evidence |
| DEP-3 | data | Non-blocking | — | Workflow operator | Historical transcripts and first-result timestamps are unavailable in inspected records |
| DEP-4 | decision | Non-blocking | — | Owner | The normal F1.7.1 plan gate precedes fresh runs; fixture approvals occur at their actual gates |
| DEP-5 | ui | Not applicable | — | — | No product UI or design assets required |
| DEP-6 | backend | Not applicable | — | — | No product backend contract required for the baseline specification |

## Details

### DEP-1 — Pinned inputs

- Installed AIDevWorkflow manifest and skill declare version `1.0.1`. All 18 manifest-listed files match their local SHA256 entries and the corresponding blobs under `skills/ai-dev-workflow/` at the local `v1.0.1` tag.
- `git rev-parse 'v1.0.1^{}'` returned `6a7cba0da146421e51988edf386fbfb3adda5f20`. Installed `scripts/workflow.py` SHA256 is `a251b28c21908b72817a50884de61cdd2d2e4fe6cdccd52cfa45da62792e1ff3`.
- `git rev-parse HEAD` returned `060b54b6769509350a801bd9aa8434362b600c00`.
- `shasum -a 256 .ai-dev-workflow/templates/spec-kit.md` returned `574d3677a6a4f773352e6ffadf959e794bd9c985e25dea0556c53f37b5296ffc`.

### DEP-2 and DEP-3 — Historical evidence

TD-25 and F1.0.5 journals and reports provide task context and recorded workflow events. TD-25 crossed versions and involved release work, so its counts are historical context. The saved-favorites example gives standard-feature context and documents limits to its verification. Historical sources establish only the events or facts they record. Missing full transcripts cannot establish total commands, interactions or questions, or the time of first useful delivery. Use field-level availability labels.

### DEP-4 — Fresh runs

The owner authorized discovery and specification, then approved the exact F1.7.1 specification for planning. The fresh-run fixtures and human approval arrangements belong in the plan. The normal plan gate controls whether execution may start; DEP-4 adds no second implementation gate. Each fixture workflow still needs explicit human approval of its actual artifacts at applicable gates. If a necessary approval or run is missing, report the baseline as incomplete.

### DEP-5 and DEP-6 — External contracts

The study observes the stable workflow and needs no product design handoff or external service contract. Any fixture input used in a fresh run must have recorded provenance.
