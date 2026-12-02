# Dependencies: F1.0.6 — Single version source and consistency tests

| ID | Type | Class | Gate | Owner | Summary |
|----|------|-------|------|-------|---------|
| DEP-1 | other | Verified | | Development | F1.0.3 engine package split is completed; current engine version comes from `aidw.__version__`. |
| DEP-2 | decision | Verified | | Owner | Approved Phase 1 roadmap defines one version source and consistency across `__version__`, skill metadata and changelog. |
| DEP-3 | decision | Non-blocking | | Release owner | The next published version number and early-release mapping are not approved; implementation can establish consistency without choosing a release number. |
| DEP-4 | environment | Verified | | Project | Python 3.9–3.13, installed stable v1.0.1 as manager, and Ubuntu/macOS/Windows are supported constraints. |
| DEP-5 | other | Verified | | Development | Installer copies the static `SKILL.md` metadata into its manifest; current docs test hard-codes 1.0.0. |
| DEP-6 | security | Verified | | Project | Release metadata must never cause installation or replacement of the current stable copy during this task. |
| DEP-7 | backend | Not applicable | | | No service contract or network API is needed to define local version consistency. |

## Details

### Current source and release boundary

At source commit `060b54b6769509350a801bd9aa8434362b600c00`, `skills/ai-dev-workflow/scripts/aidw/__init__.py` and `SKILL.md` both say `1.0.0`; `workflow.py --version` returns `AIDevWorkflow 1.0.0`. `tests/test_docs.py` asserts the literal `1.0.0`. The official published stable release and installed managing engine are v1.0.1. The source branch has an `Unreleased` changelog section and a 1.0.0 historical section; this does not itself authorize inventing a later release number.

F1.0.6 can define a canonical source, generation or exact validation for static metadata, and tests without choosing a target version. The release owner must separately decide a version and source integration strategy before publishing an F1.0.5-containing release. D-029 maps v1.1 to Phase 1; any earlier bounded release mapping is a separate decision. No tag, release, install or branch merge is part of F1.0.6 preparation.

### Compatibility and privacy

Version reporting is used by `workflow.py --version`, `SKILL.md` consumers, `install.py` copy manifests and doctor, docs/tests, and any packaged skill copy. Preserve exact public syntax and manifest meaning. Require no new runtime package, network service or private path in metadata. Tests must use temporary installs, not the verified installed v1.0.1 copy. Existing task records and approvals are out of scope.
