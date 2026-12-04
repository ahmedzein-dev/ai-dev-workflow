# Implementation Plan: F3.2.1 — Generic Engineering Profile

> Spec: v1 · 968fc72c · 968fc72c7dc62036f1cd5b207c12efda001788dae831351fee59495078836b64

## 1. Goal

Ship one concise domain-neutral generic profile.

## 2. Current Behavior

The F3.1.1 candidate at `skills/ai-dev-workflow/scripts/aidw/profiles/__init__.py`, `skills/ai-dev-workflow/scripts/aidw/profiles/profile.schema.json` reads bounded JSON and Markdown. The shipped directory currently has no profiles.

## 3. Proposed Solution

Add `generic/profile.json` and a short guide in the bundled folder beside `skills/ai-dev-workflow/scripts/aidw/profiles/__init__.py`, `skills/ai-dev-workflow/scripts/aidw/profiles/profile.schema.json`. Use stable topic IDs for purpose, users, contracts and dependencies, required outcomes, reliability, safety, privacy and verification. Use short applicability prompts and clearly distinguish examples.

## 4. Affected Areas

Bundled generic data and tests near `tests/test_profiles.py`; keep `skills/ai-dev-workflow/scripts/aidw/profiles/__init__.py`, `skills/ai-dev-workflow/scripts/aidw/profiles/profile.schema.json` as the only loader.

## 5. Implementation Steps

- **S1:** Draft and validate the bundled generic manifest and guide with the integrated registry (FR-1, EC-2).
- **S2:** Use low-impact and unknown-domain cases to verify the topic set, concise prompts and stable fallback ID (FR-2–3, EC-1–2).

## 6. Important Technical Decisions

Keep project specificity in downstream selection. Use a single short guide and avoid duplicating core workflow requirements.

## 7. Edge Cases

A trivial correction should expose the relevant verification prompt. An unknown domain should expose each approved general topic.

## 8. Testing Plan

Exercise the real installed-skill layout with the registry. Confirm stable digest, confinement of guide references and absence of writes or gate effects. Run the approved AC cases and required CI.

## 9. Risks and Dependencies

Implementation is blocked until F3.1.1 is integrated. F3.1.2 will consume the ID; it owns activation.

## 10. Expected Result

Ship one concise domain-neutral generic profile.
