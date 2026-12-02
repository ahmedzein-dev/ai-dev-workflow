# Feature Spec: F1.0.6 — Single version source and consistency test

---

## 1. Requirements

**Goal (one sentence):** A release preparer can identify one authoritative AIDevWorkflow version and detect mismatches in the engine, skill metadata, installer output and release changelog before publishing.

**User story:** As a release preparer, I want version surfaces to agree and fail validation when they drift so that I do not install or publish a misleading skill package.

**Functional requirements:**
- **FR-1:** Define exactly one canonical version declaration for the source package. `workflow.py --version`, importable `aidw.__version__`, and the static `SKILL.md` metadata must resolve to the same exact version string from that declaration or be checked against it. Keep the skill frontmatter parseable by existing agent clients without running code.
- **FR-2:** Add a deterministic consistency check that reads the package's actual source, skill metadata and installer manifest behavior, identifies the mismatched surface by name without altering files, and fails before a release artifact is treated as ready. The check must run in local CI without a network connection or new mandatory runtime package.
- **FR-3:** Replace test expectations tied to literal `1.0.0` with assertions against the canonical version. Preserve `workflow.py --version` syntax, installer manifest schema, doctor semantics, supported agent paths and Python 3.9–3.13 compatibility.
- **FR-4:** Define the changelog relationship explicitly: an `Unreleased` section may coexist with a development source version, while a package proposed as a published release must have a matching released-version heading. A consistency check must not invent, automatically bump or publish a version. Report a missing or conflicting release heading as a release-readiness failure at the relevant release check.
- **FR-5:** Ensure that a disposable install made from a candidate source reports the same version through `workflow.py --version`, `SKILL.md`, installation manifest and doctor. The actual user-level v1.0.1 installation is never changed by this feature's tests.
- **FR-6:** Keep version values and errors free of private paths and credentials. Do not change task state schema, historical records, approvals or the published v1.0.1 tag/release.

**Out of scope (do NOT build):**
- [ ] Choose the next release number, alter D-029's version mapping, publish a tag/release, merge branches or update the installed stable skill.
- [ ] Backport F1.0.5, migrate real project records, redesign the installer or introduce a version service.
- [ ] Make broad documentation rewrites unrelated to version consistency.

---

## 2. Edge Cases

| ID | Scenario | Expected Behavior |
|----|----------|-------------------|
| EC-1 | Engine version differs from `SKILL.md` metadata | Consistency check fails and names both surfaces; no automatic rewrite or install. |
| EC-2 | Installer manifest version differs from copied skill metadata | Disposable installation check fails; doctor does not falsely report a coherent copy. |
| EC-3 | Source has an `Unreleased` changelog section but no new published heading | Development consistency may pass; release-readiness check remains pending until owner chooses the actual version and matching heading exists. |
| EC-4 | Candidate claims a released version absent from changelog, or two conflicting headings exist | Release-readiness check fails with a bounded diagnostic; no publication occurs. |
| EC-5 | Version string is malformed, empty or contains unsafe control characters | Validation fails before it becomes CLI output, metadata or a manifest value. |
| EC-6 | Test environment uses Python 3.9 or Windows path conventions | Checks remain standard-library-only, deterministic and independent of the user's installed skill or private directories. |
| EC-7 | Existing v1.0.1 installation remains on disk while development source has a different version | Compare each installation or source against its own declared version; never infer that changing source silently upgraded installed copies. |

---

## 3. Constraints (must NOT change)

- **Protected files / modules:** Published `v1.0.1` tag and GitHub Release, installed user-level/project-level copies, existing task histories and approval snapshots, roadmap decisions, real project records.
- **Public contracts:** `workflow.py --version` output shape, importable `aidw.__version__`, `SKILL.md` frontmatter format, installer manifest keys and doctor behavior remain compatible.
- **Allowed packages:** Python 3.9 standard library and current development tools only. No mandatory runtime dependency or network service.
- **Architecture:** Version authority belongs to the shipped skill package. Static metadata must remain usable before Python loads; generating or validating its value is an implementation choice to be justified in the plan. Keep release-number selection separate from the consistency mechanism.
- **Scope:** Only canonical version definition, derived or checked surfaces, focused tests and minimal release-facing documentation. No F1.0.5 code change.
- **Proportional complexity and interaction impact (D-045):** A release preparer sees one clear version and one actionable mismatch if validation fails. Routine users get no new prompt, configuration step or approval gate. Include exact details on demand; do not conceal an actual version mismatch.
- **If anything is unclear:** Request a release-number decision at the release boundary; do not guess it during this task.

---

## 4. Acceptance Criteria

- **AC-1:** Given source and static skill metadata, when the canonical version is read, then `aidw.__version__`, `workflow.py --version` and `SKILL.md` agree exactly and the frontmatter remains valid.
- **AC-2:** Given a mismatch or malformed version in a disposable package copy, when consistency validation runs, then it fails with a named safe diagnostic and changes no package or installed file.
- **AC-3:** Given the current development `Unreleased` changelog and a separately selected release candidate version, when the respective development or release check runs, then the former is not falsely published and the latter requires an exact released-version heading without choosing that number automatically.
- **AC-4:** Given a disposable install from the same candidate, when CLI version, skill metadata, installer manifest and doctor are checked, then all report one version; the real v1.0.1 installation remains byte-for-byte unchanged.
- **AC-5:** Given existing CLI/API callers and docs tests, when the focused and full compatibility suites run, then output syntax, manifest structure and behavior remain compatible apart from the explicitly approved version value.
- **AC-6:** Given final code on Python 3.9 and 3.13 across Ubuntu, macOS and Windows, when unit, golden, installer, Ruff, Mypy and privacy checks run, then exact results are recorded and no new diagnostic or regression is introduced. An independent audit verifies release-version honesty and install isolation.

**Done when:**
- [ ] FR-1–FR-6 and EC-1–EC-7 have direct test or documented evidence.
- [ ] The approved plan names the canonical artifact, source-to-static-metadata relationship and release-heading rule without silently choosing a release version.
- [ ] Mismatch, malformed input, development `Unreleased`, release-heading and disposable-install cases are covered.
- [ ] Full required checks and independent audit pass on the exact final source; any pre-existing findings remain visible.
- [ ] No published release, installed skill or real project record is modified by this feature.
