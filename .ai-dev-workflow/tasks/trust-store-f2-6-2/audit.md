# Audit: Trust store: F2.6.2

**Review independence:** subagent
**Reviewer:** general-purpose subagent of the Claude Code session (claude-sonnet-5-5), read-only; one review pass, fixes verified by tests and CI (no second narrow re-review)
**Reviewed scope:** aidw/core/trust.py, store/trust.py, core/command.py, core/checks.py, api.py, cli/main.py, cli/commands.py, tests/test_trust.py, tests/test_command_identity.py, docs; approved spec v1 and plan v1

## Dimensions

- **A. Specification compliance:** FR-1 to FR-10 and AC-1 to AC-13 implemented and tested; CI 7/7 on 48880a9 including both Windows jobs. Disclosed deviations: tokenizer implements full C-runtime backslash rules, and an unresolvable program is refused before any record.
- **B. Architecture compliance:** core/trust.py is pure; store/trust.py holds all file access; api.py holds the single gate; no layer violation (test_package passes).
- **C. Code quality:** One shared effective_command used by review, confirm, gate and executor; Ruff and Mypy clean.
- **D. Security and privacy:** Store location from the OS account record only; fail-closed store checks; secret-like arguments hidden by pattern and option-word heuristics; limits (A0/A1 attribution, unpinned contents and downstream programs, resolution-to-start window) documented in docs/security.md.
- **E. Edge cases:** Relative-path resolution against cwd was a high finding (F-1, fixed); relative PATH entries ignored; delimiter misuse refused.
- **F. Regression risk:** Existing tests unchanged except the shared confirmation fixture and two intended behavior changes; existing projects must confirm once.
- **G. Test adequacy:** Marker-file proof of refusal, real store, cwd-decoy and mutation checks (six mutations killed). Gap: Windows-only behavior is proven by the Windows CI jobs only; one source-text test is a smoke check.
- **H. Scope compliance:** Only the approved trust command, guard, store, tokenizer migration and builtin list; no unapproved additions.
- **I. Reliability and performance:** Store writes atomic under the existing lock, bounded size and entry count; concurrency test passes.

## Project standards checklist

No area-specific standards files; PROJECT.md checklist items on tests, documentation and records are met.

## Findings

Severity is Critical, Important or Minor. Disposition is Open, Fixed (and re-verified), Accepted (quote the
user's words in Notes) or Deferred (Minor only). If the review found nothing, write the line
"No findings." instead of table rows.

| ID | Severity | Dimension | Finding | Location | Disposition | Notes |
|----|----------|-----------|---------|----------|-------------|-------|
| F-1 | Important | E | Relative program resolved against the process cwd for the identity but started from the repo, so a different file could run | core/trust.py, core/command.py | Fixed | Resolved against the project and an absolute-only search path; cwd-decoy and relative-PATH tests added |
| F-2 | Minor | D | execute_detailed(expected=None) is fail-open for future callers | core/checks.py | Fixed | run_check now refuses if no confirmation is held; the keyword default is kept for the approved signature |
| F-3 | Minor | D | Secret-bearing arguments not matching a pattern were printed | core/trust.py | Fixed | Option-word heuristic added; hidden in guidance, review and store; tests added |
| F-4 | Minor | C | trust -- args without --check/--command silently dropped the args | cli/commands.py | Fixed | Refused with a message; test added |
| F-5 | Minor | G | Tests used print(N) arguments and POSIX quoting assumptions that failed on Windows (found by CI) | tests/test_trust.py | Fixed | Made platform-neutral; Windows jobs green |
| F-6 | Minor | C | A literal -- as the first runtime argument is dropped by argparse; had_delimiter true for any bare -- | cli/main.py | Deferred | Consistent across review, confirm and run so not a bypass; to be handled with the F2.6.3 CLI work |
| F-7 | Minor | D | Identity pins path and tokens, not contents; small resolution-to-start window; venv files unpinned | core/trust.py | Deferred | Inherent to path-based execution; documented in docs/security.md |

## Remediation log

F-1 to F-5 fixed; unit and privacy re-run on the final code and passed; CI 7/7 on 48880a9. F-6 and F-7 deferred as stated.
