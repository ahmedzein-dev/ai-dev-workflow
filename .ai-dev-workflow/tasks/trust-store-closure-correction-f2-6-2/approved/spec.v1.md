# Feature Spec: F2.6.2 closure correction

Status: for owner approval. Corrects the closed task `trust-store-f2-6-2` (the engine has no reopen, so the correction is a follow-up task). Built from the owner's four instructions of 2026-12-10.

---

## 1. Requirements

**Interaction and effort:** No user-visible change except that a literal `--` among runtime arguments is now kept. Effort: S.

**Affected requirements:** F2.6.2 (FR-9 execution guard and the verbatim-argument contract of the trust CLI); the owner's four instructions of 2026-12-10.

**Impact notes:** Argument handling in the command-line entry point (`cli/main.py`) for `run` and `trust`; the trust tests (`tests/test_trust.py`); the final report of this task. No state schema, help text or golden file changes.

**Relevant questions:** Whether review, confirmation and execution see identical tokens; whether the first literal `--` survives on every supported Python version; whether the `execute` deviation is documented for approval.

**Goal (one sentence):** A literal `--` given as the first runtime argument is preserved by review, confirmation and execution, and the deviation record for the `execute` seam and the closure order of F2.6.2 are corrected.

**User story:**
As a project owner, I want the confirmed effective command to equal the executed one for every argument, including a literal `--`, so that the trust guarantee holds exactly.

**Functional requirements:**
- **FR-1:** (verbatim arguments) For `run` and `trust`, every token after the first `--` on the command line is passed on verbatim, including a literal `--` as the first or any later token, independent of the Python version's argument-parser behavior.
- **FR-2:** (regression coverage) Tests prove that review, confirmation and execution see the same effective command for a runtime argument list that starts with a literal `--`, for a supplemental command containing `--`, and that dropping the literal `--` yields a different, unconfirmed identity.
- **FR-3:** (deviation record) The final report documents why the public `execute` function gained the optional keyword-only `expected` parameter (the approved specification named `execute_detailed`): `run_check` reaches the executor only through the `execute` seam, which existing tests and the F2.5.2 contract rely on; the parameter defaults to `None` and changes no existing call form, return shape or error text.
- **FR-4:** (closure order) The correction task records the golden approval (owner message of 2026-12-10: help additions approved; signature-file line pending the explanation in FR-3) before the F2.6.2 closure is treated as final; the F2.6.2 task records are not edited.

**Out of scope (do NOT build):**
- Executable-content pinning or any other new trust feature.
- Any change to the approved trust design, store, identity definition or help text.
- Starting F2.5.1.

---

## 2. Edge Cases

| ID | Scenario | Expected Behavior |
|----|----------|-------------------|
| EC-1 | `run <task> <check> -- -- x` | The check receives `--`, `x`; the review, confirmation and gate use the same tokens |
| EC-2 | `trust --check <id> -- -- x`, then `run <task> <check> -- x` | The second run is a different identity and is refused as unconfirmed |
| EC-3 | A supplemental command contains a later `--` | Preserved verbatim in review and execution |
| EC-4 | No `--` on the command line | Behavior unchanged |

---

## 3. Constraints (must NOT change)

- **Protected files / modules:** the trust design, `core/trust.py`, `store/trust.py`, approvals, `state.json` schema, closed task records, the installed engine.
- **Public contracts:** All commands, options, JSON keys and help text stay as approved; the `execute` signature stays as approved with the documented deviation.
- **Allowed packages:** Python 3.9 standard library only.
- **Architecture:** Only `cli/main.py` argument handling changes; layer rules unchanged.
- **Scope:** Only the three corrections. No refactoring.
- **If anything is unclear:** Stop and ask.

---

## 4. Acceptance Criteria

- **AC-1:** Given runtime arguments starting with a literal `--`, when reviewed, confirmed and run, then the executed program receives exactly those arguments (FR-1, FR-2, EC-1).
- **AC-2:** Given the same arguments without the literal `--`, when run, then it is refused as unconfirmed (FR-2, EC-2).
- **AC-3:** Given a supplemental command containing `--`, when reviewed, confirmed and run, then it receives it verbatim (FR-1, EC-3).
- **AC-4:** Given the change, when the full suite, Ruff, Mypy, the privacy scan and the seven-job CI matrix run on the exact candidate, then all pass and no golden file changes (FR-1, EC-4).
- **AC-5:** Given the final report, when read, then it explains the `execute` parameter and lists every deviation, and the golden approval is recorded before the closure is final (FR-3, FR-4).

**Done when:**
- [ ] All requirements implemented
- [ ] All edge cases handled as specified
- [ ] Required tests pass
- [ ] CI is 7/7 on the exact candidate
