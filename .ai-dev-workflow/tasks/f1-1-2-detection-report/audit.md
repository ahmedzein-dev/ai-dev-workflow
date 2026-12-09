# Audit: F1.1.2 detection report

**Review independence:** subagent
**Reviewer:** Claude subagent (Sonnet 5.5), three adversarial rounds, 2026-12-09
**Reviewed scope:** `skills/ai-dev-workflow/scripts/aidw/adapters/report.py` (command and path display rules), the CLI command, tests, usage guide, approved spec v2 and plan v2.

## Dimensions

- **A. Specification compliance:** FR-1 to FR-8 and AC-1 to AC-5 met; FR-5 display rule implemented more strictly than the wording (closed vocabulary).
- **B. Architecture compliance:** Read-only adapter; detection is separate from rendering (a withheld path or command does not stop detection; test added).
- **C. Code quality:** Closed lists replace shape heuristics; no dead code.
- **D. Security and privacy:** Round 1 reproduced printed passphrases, short tokens, flag/value pairs and a secret-like file name; all fixed with a closed vocabulary, ASCII-only input and path withholding for CI file names; round 2 and 3 found no printed command value.
- **E. Edge cases:** EC-1 to EC-6 handled.
- **F. Regression risk:** Report output for legitimate commands outside the vocabulary is now withheld (false-positive trade-off, documented).
- **G. Test adequacy:** Adversarial command and path tests added.
- **H. Scope compliance:** No new scanners.
- **I. Reliability and performance:** Read-only, bounded.

## Project standards checklist
Ruff and Mypy clean; privacy scan clean; full suite OK.

## Findings

| ID | Severity | Dimension | Finding | Location | Disposition | Notes |
|----|----------|-----------|---------|----------|-------------|-------|
| F-1 | Critical | D | Lowercase passphrases, short digit tokens and flag/value pairs were printed in CI commands | report.py allowlist | Fixed | Closed vocabulary; adversarial tests added; re-reviewed |
| F-2 | Important | D | A secret-like CI file name was printed | report.py add() | Fixed | CI file names printed only from a fixed set; others show [path withheld] |
| F-3 | Minor | D | Short or unprefixed secret-like directory and file names in non-CI categories are printed | report.py | Deferred | Documented limit in docs/usage.md: structure report, not a secret scanner |
| F-4 | Minor | H | Nested workflow files and other CI systems are not scanned | report.py | Deferred | Documented |

## Remediation log
F-1 and F-2 fixed, re-reviewed by the same independent reviewer, 22 detection tests and the full suite pass. F-3 and F-4 are disclosed limits.
