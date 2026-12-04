# Feature Spec: F4.1.1 — Questions Ledger

## 1. Requirements

**Goal (one sentence):** Manage discovery questions and their dispositions in the existing engineering store.

**User story:** As a developer, I want to manage discovery questions and their dispositions in the existing engineering store so that I can use the result in an existing project.

**Functional requirements:**
- **FR-1:** Implement ask, answer, derive, assume and defer using the existing Q family. Keep one authoritative current Q-n per line in engineering/questions.jsonl. Capture key, text, type, rationale, impact and needed-by gate. Use the generated questions.md only as a read view.
- **FR-2:** Record an answer with its source, a derived result with a file and line reference, an assumption with its explicit basis, or a deferral with reason. Expose the disposition distinctly. Use existing revision-guarded updates and retain unrelated questions.
- **FR-3:** Read historical store records with only key and text. Surface unresolved metadata without claiming an answer. When a view update fails after saving, report the durable Q record and allow rebuilding the view without replaying the mutation.

**Out of scope (do NOT build):** Exclude automatic question selection, advanced contradiction detection, new authoritative stores and requirement approval.

## 2. Edge Cases

| ID | Scenario | Expected Behavior |
|---|---|---|
| EC-1 | Two callers review the same Q revision | Refuse a stale update and return a reload instruction. |
| EC-2 | No source supports a derived answer | Preserve the existing record and ask for a source. |
| EC-3 | Markdown is stale | Regenerate it from the authoritative log. |

## 3. Constraints (must NOT change)

- **Protected files / modules:** Historical task and approval records and installed skill copies.
- **Public contracts:** Preserve existing project records, approval stages and verification behavior.
- **Allowed packages:** Python 3.9 standard library.
- **Architecture:** Use the existing contract in `skills/ai-dev-workflow/scripts/aidw/store/engineering.py`.
- **Scope:** Exclude automatic question selection, advanced contradiction detection, new authoritative stores and requirement approval.
- **If anything is unclear:** Seek owner review for changes to authoritative storage, trust or approval semantics.

## 4. Acceptance Criteria

- **AC-1:** Given an empty project store, when asking a question, then allocate a canonical Q ID and generate its view from the same JSONL record.
- **AC-2:** Given an existing question, when answering, deriving, assuming or deferring it, then retain its ID and expose the correct source and disposition.
- **AC-3:** Given a failed view update or a legacy record, when recovering or reading it, then preserve the canonical log and do not create another question.

**Done when:**
- [ ] Record focused tests covering all specified outcomes, legacy compatibility, privacy checks, required platform CI and independent audit.
