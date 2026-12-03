# Feature Spec: F1.1.1 — Component discovery

---

## 1. Requirements

**Goal (one sentence):**
Show a developer the repository's detected components, including nested ones, with safe file evidence and honest confidence before they choose setup checks.

**User story:**
As a developer setting up AIDevWorkflow, I want to see which project components were found and why so that I can review the project structure before confirming setup.

**Functional requirements:**
- **FR-1:** Build the discovery candidate list from the existing Git inventory semantics: tracked files plus eligible untracked files from `git ls-files -co --exclude-standard -z`. Exclude ignored untracked files; keep tracked files eligible even if a later ignore rule matches them. Do not recursively scan the filesystem to replace this inventory.
- **FR-2:** Inspect currently recognized manifest types at the repository root and in nested directories within documented finite path-depth, candidate-count and read-size bounds. Report when a bound truncates coverage instead of saying discovery was complete. No new user configuration is required solely to set those bounds.
- **FR-3:** Propose one component per repository-relative directory containing one or more recognized manifests; group multiple recognized manifests in the same directory, and keep distinct nested manifest directories distinct. Return components in stable path order, including a root component when the root has recognized evidence. Do not merge components merely because they share a technology.
- **FR-4:** Each component record states its repository-relative path, supported technologies, supported frameworks and package managers where evidence permits, evidence file paths or marker names, and a qualitative confidence label with a reason. Do not expose manifest values or infer a framework from a file name alone. Leave unsupported or uncertain attributes explicitly unknown.
- **FR-5:** Make component records available as an additive `components` field in the read-only `discover_setup`/`init --discover --json` result and a concise human-readable component summary. Existing `suggested_checks` IDs, commands, order, required flags and confirmation behavior remain unchanged for root single-technology repositories; any JSON or text golden change caused by the added component view is isolated and reviewed.
- **FR-6:** New component inspection must reject absolute and parent-traversal paths, avoid following a candidate symlink outside the repository, and handle unreadable, malformed, non-text or over-bound manifests without crashing or falsely reporting high confidence. Keep evidence and diagnostic text free of credential values. A legacy root manifest that is an external symlink may be omitted from recommendations with an explicit safety explanation; ordinary root regular-file behavior is preserved.
- **FR-7:** Discovery is read-only: it does not edit project configuration, choose checks, run discovered commands, install packages or query a network service. Unknown manifest types remain unknown rather than triggering a guessed adapter.

**Out of scope (do NOT build):**
- [ ] Comprehensive language/tool/CI detection report (F1.1.2), component-scoped check IDs and duplicate-check repair (F1.1.3/TD-03), declarative adapters (F1.2.1–F1.2.2), config schema 2/per-component `cwd` (F1.4.1), new ecosystem support, automatic setup, or migration of real project records.

---

## 2. Edge Cases

| ID | Scenario | Expected Behavior |
|----|----------|-------------------|
| EC-1 | Root Flutter manifest with existing checks | Root component includes `pubspec.yaml` evidence; current Flutter check recommendations and confirmation stay the same. |
| EC-2 | Separate nested Flutter, Node and Python manifest directories | Each recognized directory appears once as a separate component with relative evidence and stable ordering; component display does not claim all their checks are configured. |
| EC-3 | An eligible untracked manifest and an ignored untracked manifest | The eligible untracked manifest can identify a component before first commit; the ignored one is not read or reported. A tracked file is still eligible despite a later matching ignore rule. |
| EC-4 | Several manifests in one directory, plus a child package manifest | Same-directory evidence is grouped once; child manifest directory remains a separate component with its own evidence. |
| EC-5 | Candidate symlink points outside the repository or path contains traversal | New component inspection reads no external target and reports omission or uncertainty; no credential-bearing content appears in output. |
| EC-6 | Manifest is unreadable, malformed, non-text or beyond a documented bound | Discovery continues for other eligible files and exposes the affected component's uncertainty or incomplete coverage without a high-confidence false claim. |
| EC-7 | No recognized manifests | The component list is empty with a clear explanation; existing setup suggestions and user choice are not replaced by guessed technology. |
| EC-8 | Mixed technology repository would create duplicate `test` check IDs | Components remain separately visible, but the current check-ID limitation is disclosed as TD-03 and not reported as fixed. |

---

## 3. Constraints (must NOT change)

- **Protected files / modules:** Do not alter workflow approvals, state persistence, check execution, installed v1.0.1, completed task records, or roadmap decisions. Keep F1.2/F1.4 implementation separate.
- **Public contracts:** Preserve `aidw.api.discover_setup(repo=...)` and `init --discover` behavior for existing root recommendations, including the existing `suggested_checks` list and confirmation rules. The proposed additive `components` field is new and requires this spec's owner review; do not silently change existing check entries.
- **Allowed packages:** Python 3.9+ standard library and existing Git dependency; no new runtime packages without approval.
- **Architecture:** Extend inspected `aidw/adapters/detect.py::project_files`/detection and `aidw/core/setup.py::discover_project` through a narrow read-only component-discovery result. `aidw/api.py::discover_setup` already returns the setup proposal, so an additive component view follows that path. Exact implementation structures and bounded resource values belong in the later approved plan, after coordination with F1.2.1's root/evidence interface.
- **Scope:** Only files needed for component discovery, its presentation, tests and task records. Preserve the TD-03/F1.1.3 boundary and avoid unrelated refactoring.
- **If anything is unclear:** ask at the relevant existing gate; do not invent a technology or approval.

---

## 4. Acceptance Criteria

- **AC-1:** Given root and nested Flutter, Node and Python manifest fixtures, when component discovery runs twice, then it returns the same stable, repository-relative component paths and grouping with evidence for each recognized component.
- **AC-2:** Given tracked, eligible untracked and ignored untracked manifests, when discovery runs before first setup, then it includes the first two eligible categories according to Git inventory and excludes ignored untracked paths without scanning them.
- **AC-3:** Given supported, ambiguous and unknown manifest evidence, when component records are produced, then supported attributes have a justified confidence and evidence reference while unsupported attributes remain unknown and no secret-bearing value is printed.
- **AC-4:** Given external symlinks, traversal attempts, unreadable and over-bound inputs, when discovery runs, then it reads no external target, explains incomplete coverage or uncertainty, and continues safely for other eligible files.
- **AC-5:** Given an existing root single-technology project, when `discover_setup` and both `init --discover` forms run, then existing suggested-check entries, order, commands and user confirmation remain equivalent while any additive component output and golden changes are explicit and reviewed.
- **AC-6:** Given a repository with no recognized manifests or with mixed technologies sharing a check ID, when discovery runs, then it neither guesses a component nor claims component-scoped checks are complete; it writes no project configuration and executes no discovered command.
- **AC-7:** Given the final approved implementation, when the relevant unit, compatibility, golden, privacy, Ruff/Mypy and CI checks run on Python 3.9/3.13 across Ubuntu, macOS and Windows, then no new diagnostics or regressions attributable to F1.1.1 are introduced and all required checks have recorded outcomes.

**Done when:**
- [ ] FR-1–FR-7 and EC-1–EC-8 have recorded evidence against the final source; no unapproved scope is claimed.
- [ ] Existing root recommendations and historical API/CLI behavior are checked, with any intentional additive output and golden change reviewed.
- [ ] Tests cover nested, untracked, ignored, grouping, symlink, malformed, bound and empty-repository behavior without external reads or configuration writes.
- [ ] Required unit, security, compatibility, Ruff/Mypy, privacy and supported-platform CI checks run with exact results; pre-existing diagnostics stay visible and no new diagnostics are accepted as debt.
- [ ] An independent audit reviews scope, evidence/confidence honesty, path safety, backwards compatibility, and remaining TD-03/TD-04 limits before final acceptance.
