# Implementation Plan: F1.1.1 — Component discovery

> Spec: v1 · b4471fc1
> Frozen once approved. Progress is recorded with `workflow.py step`, never by editing this plan.

## 1. Goal

Add a bounded, read-only view of root and nested repository components with relative evidence and honest confidence, while preserving the existing root setup recommendations and consent behavior. The sole intentional exception is the approved refusal to read an external root-manifest symlink.

## 2. Current Behavior

`aidw.adapters.detect.project_files` gets tracked plus eligible untracked paths using `git ls-files -co --exclude-standard -z`. `detect_checks` reads root manifests and builds a flat list of check proposals, deduplicating by check ID; it does not identify nested components. `aidw.core.setup.discover_project` returns the proposal, `aidw.api.discover_setup` exposes it, and `aidw.cli.commands.print_discovery` prints its human view. `tests/test_setup.py` pins root Flutter, Node and Python checks and confirmation behavior; `tests/golden/init-discover.json` pins structured output. Current `_read` can follow symlinks. TD-04 tracks root-only discovery; TD-03 and F1.1.3 own duplicate component-scoped check IDs.

## 3. Proposed Solution

Use the existing Git inventory as the only candidate source. Normalize and sort repository-relative POSIX paths; reject absolute, parent-traversal, empty and malformed paths before inspecting them. A manifest allowlist based on the technologies already recognized by `detect_checks` identifies directories containing `pubspec.yaml`, `package.json`, Python packaging/configuration manifests, `go.mod`, `Cargo.toml`, Gradle/Maven manifests, .NET project/solution files, `Gemfile`, or `Package.swift`. Do not infer a component merely from a generic `Makefile`, lockfile, translation folder or arbitrary source extension. Group all recognized manifests in one directory into one component; keep child directories distinct. Use `.` for a root component and stable path order. A bare file name is evidence of a candidate, not proof of a framework.

Introduce a narrow internal component record with `path`, supported `technologies`, `frameworks`, `package_managers`, evidence paths, qualitative `confidence` and reason, plus an explicit uncertainty/coverage note where relevant. Evidence paths are repository-relative and values from manifests are never copied into the report. Only assign a framework or package manager when the bounded file evidence supports it; malformed, unreadable or unsupported content stays unknown. A single `components` key is added to the read-only API/JSON proposal, and `print_discovery` gets a concise summary that names coverage gaps. This view does not select, execute, configure or namespace checks. Existing `suggested_checks` entries and their order remain unchanged for ordinary root projects. Golden output changes caused by the additive component view are reviewed explicitly.

Resource limits are fixed implementation constants, not user settings: at most eight directory segments below root, 4,096 recognized candidate manifest paths inspected per invocation, and 256 KiB read from any manifest. Sort before applying a limit so truncation is deterministic; return a coverage warning with the bound and omitted count where countable. The Git inventory itself retains its current behavior. These conservative ceilings keep discovery predictable on large repositories; tests must exercise exact boundaries and the owner may adjust constants during plan review before implementation.

Treat every candidate path component as untrusted. Reject any symlink/reparse segment, including intermediate directories, and verify canonical containment before opening a manifest. A safe-reader helper owns this policy for all new content reads, uses no-follow descriptor opens and regular-file checks where supported, and validates the opened handle before reading bounded bytes. Where a platform cannot establish a safe handle, skip content inspection and report uncertainty rather than risk an outside-repository read. Keep path-only component discovery available in that case. Apply the same safety rule to a legacy root external-manifest symlink: omit its recommendations with a clear explanation, preserving regular root-file behavior. Static and concurrent symlink-swap tests must not observe outside content; if a platform cannot meet that test with its available APIs, report the limitation and do not claim the criterion Passed.

The shared contract coordinated with F1.2.1 is: an absolute repository root, a normalized sorted tuple of eligible repository-relative POSIX paths, an optional component-relative root (`.` at repository root), and repository-relative evidence in results. F1.2.1's evaluator may accept that contract without importing F1.1.1's presentation or changing `detect_checks`. Before parallel code edits, the integration owner assigns ownership of any reusable safe-reader helper and reviews shared signatures. Neither feature's planning approval authorizes the other implementation.

## 4. Affected Areas

- `skills/ai-dev-workflow/scripts/aidw/adapters/detect.py`: preserve current root check builder; add or call bounded component discovery over the same Git inventory.
- `skills/ai-dev-workflow/scripts/aidw/core/setup.py`: add `components` and coverage note to the discovery proposal without changing check selection.
- `skills/ai-dev-workflow/scripts/aidw/cli/commands.py`: print concise component and incomplete-coverage information in the human `init --discover` view.
- A small internal safe-manifest path/read helper only if required for reuse; coordinate its ownership with F1.2.1.
- `tests/test_setup.py` and focused security/compatibility tests; `tests/golden/init-discover.json` only after reviewing the exact additive diff. Task records capture scope, checks and audit evidence.

## 5. Implementation Steps

- **S1:** Pin contracts (FR-1, FR-5, EC-1, EC-3). After plan approval and official preflight, record the baseline `discover_setup`, text/JSON `init --discover`, root Flutter/Node/Python check entries and goldens on exact source. Freeze the eligible-file and evidence-path interface with F1.2.1 before shared edits.
- **S2:** Safe bounded inventory (FR-1, FR-2, FR-6, EC-3, EC-5, EC-6). Add manifest candidate filtering, deterministic bounds, full-path symlink containment and safe bounded reads. Expose omission/uncertainty without content leakage. Test intermediate links, root external links, malformed paths and read errors on supported platforms.
- **S3:** Component model (FR-3, FR-4, EC-2, EC-4, EC-7, EC-8). Group recognized manifests by directory; derive only evidence-supported technology/framework/package-manager attributes, qualitative confidence and coverage notes. Preserve distinct nested directories and stable order.
- **S4:** Presentation and compatibility (FR-5, FR-7, EC-1, EC-7, EC-8). Add API/JSON `components` and concise human summary. Keep `suggested_checks` and consent untouched, except the approved external root-symlink refusal. Review any golden difference; do not treat component visibility as configured monorepo checks.
- **S5:** Verification and repair (AC-1–AC-7). Run focused safety, grouping, untracked/ignore, truncation, CLI/API, compatibility and golden tests; then full unit/security suite, Ruff 0.17.6, Mypy 1.20.2, privacy and Python 3.9/3.13 CI on Ubuntu, macOS and Windows. Compare diagnostics to the pinned pre-feature baseline and fix only regressions in scope.
- **S6:** Independent audit and report (all FR/EC). Have an independent reviewer examine outside-read protection, evidence/confidence claims, root parity, exact diff, bounds and TD-03/TD-04 limits. Recheck final source and evidence fingerprints; report unresolved platform limitations honestly. No closure before the official workflow permits it.

## 6. Important Technical Decisions

- **Inventory:** Reuse `project_files` rather than a new filesystem crawl; this preserves tracked files even under a later ignore rule and excludes ignored untracked files. Git output is still validated as untrusted paths.
- **Grouping:** One component per manifest directory, not per technology. This avoids duplicate records for mixed manifests while preserving nested boundaries. Component-scoped checks remain F1.1.3.
- **Confidence:** Qualitative evidence and a reason, never a numeric score without calibration. A known manifest can establish a candidate; framework/package-manager claims need content evidence.
- **Safety:** Prefer no-follow handle validation and safe omission to following a symlink for richer metadata. This intentionally changes only the approved external root-manifest case.
- **Complexity (D-045):** One additive view, no mandatory configuration or setup question. Developer effort is a short review of detected components; details and coverage warnings stay visible on demand. No new depth system or gate is introduced.

## 7. Edge Cases

EC-1 pins root recommendations; EC-2 and EC-4 test grouping and child paths; EC-3 tests tracked, eligible untracked and ignored untracked files; EC-5 and EC-6 test each candidate path segment, unreadable/malformed/over-limit input and safe uncertainty; EC-7 tests empty detection; EC-8 makes the duplicate-ID limitation explicit. Also test Git inventory errors and case-sensitive/case-insensitive path collisions without silently merging distinct evidence. A concurrent path swap is a security test, not a reason to relax safety to obtain a match.

## 8. Testing Plan

For AC-1/AC-3, run discovery twice over synthetic root/nested Flutter, Node, Python and mixed-manifest fixtures; compare ordered records, relative evidence and justified unknowns. For AC-2, create tracked files later matched by ignore, eligible untracked files and ignored untracked files; assert only eligible paths are inspected. For AC-4, use disposable symlinks at final and intermediate segments, traversal, unreadable/large/malformed files and simulated races; assert no outside marker or credential value appears in output. For AC-5, byte-compare pre/post `suggested_checks`, command order, required flags, CLI consent, API output and reviewed goldens on regular root projects. For AC-6, verify no setup write/command execution and explicit TD-03 limitation. For AC-7, run the configured suite and CI matrix on the exact final source, record Ruff/Mypy baseline and results, privacy scan and independent audit. Use disposable repositories only; do not migrate real records.

## 9. Risks and Dependencies

The approved specification is frozen at `b4471fc1`; this plan needs its own owner approval before code. DEP-1–DEP-3 are verified; the owner has accepted the proposed representation and external root-symlink safety exception. The F1.2.1 interface is coordination, not a hidden feature dependency. Shared detector/setup files and safe path helpers may conflict if implemented in parallel; assign ownership before integration. Static link checks are simpler than atomic protection against adversarial replacement; never claim stronger Windows protection than actual handle-level tests demonstrate. Large repositories may be truncated with an explicit warning. Root check parity is essential; F1.1.3, F1.2.2 and F1.4.1 remain separate. No source, installed engine, published release or roadmap file is changed by this plan.

## 10. Expected Result

The developer sees bounded, evidence-backed root and nested components before setup, understands any uncertainty, and retains the existing human choice and root check recommendations. Unknown or unsafe paths are omitted honestly. This does not deliver complete monorepo check configuration.
