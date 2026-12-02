# Audit: F1.0.6 — Single version source and consistency tests

**Review independence:** separate read-only Codex reviewer; primary implemented the corrections.
**Reviewed scope:** approved F1.0.6 spec and plan, local implementation diff, new checker and tests. This is a local candidate audit, not a CI or release audit.
**Source fingerprint:** `5769361bb77e4ee008323eab23d79a339b87979eac101aa1797774a7437b273e`.

## Findings and disposition

| ID | Severity | Finding | Disposition | Evidence |
|----|----------|---------|-------------|----------|
| F-1 | Important | Release mode accepted the historical 1.0.0 heading while current changes remained Unreleased. | Fixed and independently re-verified | Explicit `--release-version` is required; release mode rejects a nonempty Unreleased section and `.dev` versions. Focused release tests pass. |
| F-2 | Important | Doctor could print an unsafe, tampered SKILL metadata version. | Fixed and independently re-verified | Doctor validates bounded syntax before display and prints `unknown` for unsafe data; regression test passes. |
| F-3 | Important | Disposable install parity was only simulated by a copied tree and fake manifest. | Fixed and independently re-verified | Positive test uses `install.copy_skill`, verifies the installed checker, then tests manifest drift; existing installer tests verify doctor. |

The initial verdict was NO-GO. The same independent reviewer performed a focused read-only re-review of all three corrections and reported GO within that scope. No files were edited by the reviewer. Cross-platform CI and final integrated release audit remain pending.
