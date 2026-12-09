# Implementation Plan: F1.1.2 Detection report for missing capabilities

> Spec: v2 · 0c43a216 (full SHA-256 `0c43a21689a09f946fc7078acbf2556a77589598528095b5eca61b8c98fa6806`)
> Frozen once approved. Progress is recorded with `workflow.py step`, never by editing this plan.

## 1. Goal

Add a read-only `detect` command that reports databases, infrastructure as code, Docker, CI commands (including multi-line blocks), instruction files and tools on PATH, each with evidence and confidence.

## 2. Current Behavior

`adapters/detect.py` provides `project_files` (repository file listing), `_read` (safe manifest reader via `safe_manifest.read_manifest`), `_tool_found` (PATH lookup) and `ci_commands` (single-line GitHub `run:` only, capped at 12). `core/setup.py` `discover_project` collects them for `init`. `cli/main.py` registers commands; `discover` is the task discovery command. Nothing reports databases, IaC, Docker, other CI systems, instruction files or a tool inventory.

## 3. Proposed Solution

A new module `adapters/report.py` with pure functions `detect_report(repo) -> dict` and `render_report(report) -> str`. It lists files with `project_files`, reads manifests only through `_read`, and returns items `{category, name, evidence: {path, detail, line?}, confidence}` plus `skipped` entries with reasons. One small matcher function per category (databases, iac, docker, ci, instructions) and a tools step that maps detected items to tool names and checks them with `shutil.which` without executing. CI parsing is a small line scanner for `run: |`, `run: >` and `script:` lists that tracks indentation, skips blanks and comments, and records line numbers; it avoids a YAML dependency. Environment and compose values are never copied; only keys, service names and image names are. `cmd_detect` in `cli/commands.py` prints the text or `--json`; the parser entry is added in `cli/main.py`. The existing `ci_commands` and recommended checks are not modified. Alternative considered: extending `discover_project`; rejected because it would change `init` output and golden files.

## 4. Affected Areas

`skills/ai-dev-workflow/scripts/aidw/adapters/report.py` (new), `cli/commands.py`, `cli/main.py`, `docs/usage.md`, `tests/test_detection_report.py` (new), `tests/golden/workflow-help.txt` (reviewed diff).

## 5. Implementation Steps

- **S1:** Report skeleton, evidence and confidence model, skipped-file reasons, symlink and size handling, secret-safe output, and the `detect` command with `--json` (FR-1; EC-1, EC-2, EC-4).
- **S2:** Databases, IaC and Docker matchers (FR-2, FR-3, FR-4; EC-3).
- **S3:** CI scanner for GitHub, GitLab, CircleCI and Azure files with multi-line blocks, line references and the FR-5 display rule that withholds any command text not provably value-free (FR-5; EC-3, EC-6).
- **S4:** Instruction files and the tools-on-PATH step (FR-6, FR-7; EC-5).
- **S5:** Usage guide, golden help diff presented for owner review, full suite, privacy, Ruff, Mypy and CI.

## 6. Important Technical Decisions

Line scanning instead of a YAML parser keeps the standard-library constraint and gives line numbers; it reports lower confidence when structure is unclear. A new command keeps `discover` and `init` output unchanged (AC-3).

## 7. Edge Cases

EC-1 empty report; EC-2 unreadable, symlinked or large files go to `skipped` with a reason; EC-3 malformed files give low-confidence items with a note and never raise; EC-4 only keys and names are emitted; EC-5 `os.access` X_OK check on the resolved executable; EC-6 comments and blanks skipped, duplicates removed.

## 8. Testing Plan

`tests/test_detection_report.py` uses disposable repositories: per-category fixtures (AC-1), multi-line and GitLab fixtures with line numbers (AC-2), a root-level repository comparing `discover` and recommended checks before and after (AC-3), a no-write and secret-sentinel check (AC-4), and PATH fixtures with a fake executable and a non-executable file (AC-5). Then the full suite, privacy scan, Ruff, Mypy and cross-platform CI.

## 9. Risks and Dependencies

False positives from name-only matches, mitigated by confidence levels. Windows path and symlink behavior is covered by the existing safe reader and CI. Golden help changes only by the reviewed diff. No open dependencies.

## 10. Expected Result

`workflow.py detect` prints a read-only, evidence-based report of the repository's databases, infrastructure, containers, CI commands, instruction files and tools, with no secrets and no changes.
