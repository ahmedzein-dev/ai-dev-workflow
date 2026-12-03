# Implementation Plan: F2.1.1 — Declarative gate table

> Spec: v1 · fdb9cfe6
> Frozen once approved. Progress is recorded with `workflow.py step`.

## 1. Goal

Express the current feature lifecycle in one declarative gate table, preserving observable behavior.

## 2. Current Behavior

`aidw/core/gates.py::forward_problems` selects stage entry checks, `transition` enforces permitted moves, and `aidw/constants.py` defines the stage order. API approval methods control approval-only transitions.

## 3. Proposed Solution

Define ordered stage descriptors, allowed forward edges and named entry predicates in code. Derive existing stage order from the table and preserve exported constants and API contracts. Keep current approval-only, backward, fixing and early final-report conditions.

Base the transition predicates on `aidw/core/gates.py` and the current ordered stage names from `aidw/constants.py`.

## 4. Affected Areas

`aidw/core/gates.py`, the stage definitions in `aidw/constants.py`, and scenario/golden tests. Touch API or CLI wiring only where needed to consume the same table.

## 5. Implementation Steps

- **S1:** Pin the existing stages, edges, predicate order, messages and historical outcomes (FR-1–4).
- **S2:** Introduce the feature table, connect named entry predicates, and switch existing consumers while preserving the public exports (FR-1–4).
- **S3:** Prove equivalence of model, events, output and historical records. Run the required CI and independent audit.

## 6. Important Technical Decisions

Use a static table with named predicates. Keep approval and effective policy calculations in the existing code, and do not accept project-supplied expressions. Keep the public feature contract as the compatibility baseline.

## 7. Edge Cases

Cover same-stage refusal, proposed future mode rejection, skipped forward edges, early report and backward requirements, TESTING to AUDIT/FIXING, stale evidence and gated approval transitions.

## 8. Testing Plan

Compare old and new transition outcomes and ordered diagnostics in deterministic scenarios. Run approval and TD-25 tests, golden byte comparisons, public CLI API compatibility, historical read-only checks, and the Python 3.9/3.13 three-OS CI matrix with privacy, Ruff and Mypy.

## 9. Risks and Dependencies

Implementation waits for phase resequencing and approval of this exact plan. A behavioral change requires separate approval, even if the new implementation is simpler.

## 10. Expected Result

The current feature mode behaves as before and has a single table that later modes and depth can consume.
