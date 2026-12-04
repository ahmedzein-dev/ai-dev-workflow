# Implementation Plan: F4.1.1 — Questions Ledger

> Spec: v1 · d1ac8d40 · d1ac8d40023438a45c4983178da6fda5dd6766693a58f0d75cf33ca4d5011d51

## 1. Goal

Record discovery questions and answers in the existing Q log.

## 2. Current Behavior

`skills/ai-dev-workflow/scripts/aidw/store/engineering.py`, `skills/ai-dev-workflow/scripts/aidw/records/engineering.py` handles Q records in `engineering/questions.jsonl`, guarded updates, and a generated Markdown view.

## 3. Proposed Solution

Implement ask, answer, derive, assume and defer against `skills/ai-dev-workflow/scripts/aidw/store/engineering.py`, `skills/ai-dev-workflow/scripts/aidw/records/engineering.py`. Preserve canonical Q IDs and revisions. Record typed metadata, answer source including file and line for derivation, assumption basis and deferral reason. Generate `questions.md` through the existing store from current records.

## 4. Affected Areas

`skills/ai-dev-workflow/scripts/aidw/store/engineering.py`, `skills/ai-dev-workflow/scripts/aidw/records/engineering.py`, engineering commands, ledger fixtures and short CLI guidance.

## 5. Implementation Steps

- **S1:** Add typed question projections and creation with Q IDs, needed-by gate and generated view (FR-1, EC-3).
- **S2:** Implement disposition changes with source requirements and expected revision (FR-2, EC-1–2).
- **S3:** Verify legacy minimal Q records and recover a stale view without replaying changes (FR-3).

## 6. Important Technical Decisions

Keep one authoritative Q record per ID. Following a write/view split failure, retain the log mutation and offer a view rebuild.

## 7. Edge Cases

Check missing source, stale revision, legacy key/text, refusal of invalid dispositions and an interrupted view update.

## 8. Testing Plan

Inspect the exact JSONL source and Markdown regeneration. Run Q, engineering-store, privacy, CLI and platform checks.

## 9. Risks and Dependencies

F2.7.1 is integrated. Automatic next-question selection, broad contradiction handling and gate enforcement remain in their separate tasks.

## 10. Expected Result

Record discovery questions and answers in the existing Q log.
