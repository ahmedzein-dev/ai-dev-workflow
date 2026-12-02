# Implementation Plan: F1.0.6 — Single version source and consistency tests

> Spec: v1 · ed47de3e
> Frozen once approved. Progress is recorded with workflow.py step, never by editing this plan.

## 1. Goal

Make aidw.__version__ the single source version declaration and verify shipped static and installed version surfaces against it before release. Do not choose a new version, install a skill or publish a release.

## 2. Current Behavior

At source 060b54b, `skills/ai-dev-workflow/scripts/aidw/__init__.py` and `skills/ai-dev-workflow/SKILL.md` both say 1.0.0; `workflow.py --version` imports the former. `scripts/install.py::skill_name_and_version` reads static metadata and copy_skill writes it into .aidw-install.json. cmd_doctor compares file hashes but does not check that the manifest version agrees with copied metadata and engine. `tests/test_docs.py` hard-codes 1.0.0; `tests/test_package.py` already compares CLI output to the imported version. `CHANGELOG.md` contains Unreleased and the historical 1.0.0 heading. The published and installed stable v1.0.1 is a separate copy.

## 3. Proposed Solution

Retain `aidw/__init__.py::__version__` as the only editable package version declaration. Keep `SKILL.md` frontmatter static and parseable by agents; a standard-library checker compares it exactly to the canonical value and CLI output. Validate a bounded printable dotted numeric version with an optional development suffix; reject empty, unsafe and malformed values without echoing them. The checker reads one selected checkout or disposable copy and changes no files.

Development mode permits Unreleased while requiring source, CLI and static metadata consistency. Explicit release mode requires exactly one matching released-version heading in CHANGELOG.md and rejects missing or conflicting headings. It never guesses the next number or treats Unreleased as publication evidence.

For installed copies, validate .aidw-install.json schema and version against the copied metadata and engine. Narrowly extend install.py doctor so a mismatched manifest is an error even if canonical and agent copies have matching file hashes. Preserve manifest keys, copy/link layout and output shape. Tests install only into disposable locations, never the real v1.0.1 copy. Add the cheap development check to CI; leave the current source version unchanged until a separate owner release decision.

## 4. Affected Areas

- `skills/ai-dev-workflow/scripts/aidw/__init__.py`: canonical version declaration remains here.
- `skills/ai-dev-workflow/SKILL.md`: static metadata remains, without silent bump.
- `skills/ai-dev-workflow/scripts/install.py`: narrow manifest-version validation in doctor.
- `tools/check_version_consistency.py`: read-only source, install and changelog consistency checks.
- `.github/workflows/tests.yml`: run development check in CI.
- `tests/test_docs.py`, `tests/test_install.py`, `tests/test_package.py` and focused version tests: canonical expectations and disposable mismatch cases.
- Minimal release-facing docs only if needed; no historical changelog rewrite.

## 5. Implementation Steps

- **S1:** (FR-1, EC-7) After plan approval run official preflight. Pin CLI, import, SKILL metadata, manifest, doctor and changelog behavior plus Ruff/Mypy baseline. Confirm installed v1.0.1 lies outside all test destinations.
- **S2:** (FR-1–FR-2, EC-1, EC-5) Implement read-only canonical/static/CLI checks with safe version syntax and named diagnostics. Test mismatches in disposable copies.
- **S3:** (FR-4, EC-3–EC-4) Add explicit development and release-heading modes. Test Unreleased, missing, duplicate and conflicting release headings without choosing a release number.
- **S4:** (FR-3, FR-5, EC-2, EC-6–EC-7) Replace literal test expectations and strengthen installer manifest/doctor validation. Test disposable user/project copies, CLI and metadata parity, manifest drift and safe cleanup.
- **S5:** (FR-2, FR-6) Add development checker to CI. Run focused then full compatibility, golden and installer tests, Ruff 0.17.6, Mypy 1.20.2 and privacy against final code. Obtain Python 3.9/3.13 and three-OS CI when authorized; report pending platforms honestly.
- **S6:** (all AC) Obtain one focused independent read-only audit of version honesty, heading logic, installer isolation and cross-platform parsing. Fix in-scope findings, refresh invalidated evidence and report the final fingerprint. No automatic closure, push, tag or install.

## 6. Important Technical Decisions

- Keep the existing imported aidw.__version__ declaration. Static SKILL frontmatter cannot import code, so validate it rather than generating it or creating another editable source.
- One checker with explicit development and release modes avoids confusing Unreleased with a published version. A separately chosen version and matching heading remain release prerequisites.
- Doctor checks each installed copy against itself, not against development source or the global stable installation.
- D-045: routine users get no prompt or configuration. A release preparer sees the named mismatch, with details available on demand; actual conflicts remain visible.

## 7. Edge Cases

EC-1 compares engine and frontmatter. EC-2 mutates only a disposable manifest and requires doctor failure. EC-3 permits Unreleased in development. EC-4 rejects absent, duplicate or conflicting release headings. EC-5 rejects malformed/control-bearing values without echoing them. EC-6 covers Python 3.9 and Windows paths. EC-7 verifies source and installed copies independently and never infers an automatic upgrade.

## 8. Testing Plan

AC-1 checks import, CLI and parseable frontmatter. AC-2 mutates each surface separately in disposable copies and verifies named non-writing failures. AC-3 checks development Unreleased and release-heading rules. AC-4 installs disposable copies and compares CLI, SKILL, manifest and doctor; tampering causes failure without touching the user installation. AC-5 runs public CLI, installer, docs and golden tests with only approved version-dependent assertions changed. AC-6 runs full unit/security/compatibility, pinned Ruff/Mypy, privacy and exact-candidate platform CI. Independent audit checks source fingerprints, release-number honesty and install isolation.

## 9. Risks and Dependencies

The specification ed47de3e is approved; this plan needs exact owner approval before implementation. DEP-3 is non-blocking for the mechanism but blocks choosing/publishing the next version. A strict parser could reject future metadata syntax, so supported syntax must be pinned before implementation. No real installation, published tag, historical task record or roadmap file changes.

## 10. Expected Result

A release preparer can verify source, static metadata, CLI and disposable installation versions with one deterministic check, then require a matching changelog heading in release mode. The current installed v1.0.1 and published release remain unchanged; the next version remains an explicit owner decision.
