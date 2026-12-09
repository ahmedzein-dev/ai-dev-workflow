# Feature Spec: F1.1.2 Detection report for missing capabilities

---

## 1. Requirements

**Interaction and effort:** One new read-only command, `detect`, is added. No stage, gate, approval or record change, and the existing `discover` task command and recommended checks are untouched. The simplest alternative, extending the recommended-checks list, was rejected because these items are facts to report, not checks to run.

**Goal (one sentence):**
Show an engineer what the repository contains beyond languages and package managers, each item with its evidence and confidence, without applying anything.

**User story:**
As an engineer adopting the workflow, I want one report of databases, infrastructure, containers, CI, instruction files and available tools so that setup and questions start from facts.

**Already covered (not rebuilt):** languages, frameworks, package managers, build and test checks, Makefile test targets, tool presence for recommended checks and single-line GitHub `run:` commands.

**Functional requirements:**
- **FR-1:** Add read-only `detect [--json]` that prints detected items by category. Each item has a category, name, evidence (file path and the matched key or line) and confidence: high for an explicit file or key, medium for an inference from a dependency or command, low for a name match only. It writes nothing and applies nothing.
- **FR-2:** Databases: services and images in compose files, database client dependencies in common manifests (PostgreSQL, MySQL, Redis, MongoDB, SQLite) and migration directories.
- **FR-3:** Infrastructure as code: Terraform files, Pulumi, CloudFormation or SAM templates, Helm charts, Kubernetes manifests and Ansible playbooks.
- **FR-4:** Docker: Dockerfile, compose files, `.dockerignore` and base images.
- **FR-5:** CI: GitHub Actions, GitLab CI, CircleCI and Azure Pipelines files, reporting every command from multi-line `run:` blocks (`|` and `>`) and `script:` lists with its file, line and confidence. A command's text is shown only when each of its segments uses a known build, test or lint tool with flags that carry no value and plain words or paths; any other command is reported as `[command withheld]` with its file and line, and its tool when it can be inferred. A multi-line block or continuation containing a withheld line is withheld as a whole.
- **FR-6:** Instruction files: `CLAUDE.md`, `AGENTS.md`, `GEMINI.md`, Cursor rules and Copilot instructions.
- **FR-7:** Tools on PATH: the tools implied by the detected items (for example docker, terraform, kubectl, helm, psql), each marked found or missing without executing them.

**Out of scope (do NOT build):**
- [ ] Applying, confirming or recording detection results, new adapters (F1.2.x), multi-component check scoping (F1.1.3, F1.4.1), running any detected tool, reading secret values.

**Affected requirements:** F1.1.2 in PHASE_01.md; the existing detection and recommended checks stay compatible.

**Impact notes:** A new detection report module under `adapters/`, a new `detect` command in the CLI, the usage guide and the golden help output change; recommended checks and golden `discover` output do not.

**Relevant questions:** Not applicable — no blocking question remains open; confidence levels are qualitative by design.

---

## 2. Edge Cases

| ID | Scenario | Expected Behavior |
|----|----------|-------------------|
| EC-1 | The repository is empty | The report says nothing was detected and exits successfully. |
| EC-2 | A manifest is a symlink or too large | It is skipped with a named reason and never followed. |
| EC-3 | A YAML or HCL file is malformed | The item is reported at low confidence with a parse note; no crash. |
| EC-4 | A compose or env file holds secret values | Only keys and paths are printed, never values. |
| EC-5 | A tool is on PATH but not executable | It is reported missing. |
| EC-6 | A `run:` block holds many lines or comments | Every command line is reported once (its text, or `[command withheld]`); comments and blanks are skipped. |

---

## 3. Constraints (must NOT change)

- **Protected files / modules:** Historical records, approved snapshots, the installed engine and recommended-check logic.
- **Public contracts:** Existing commands and arguments, `discover` output, v1.0.0 golden outputs for single-technology repositories.
- **Allowed packages:** Python 3.9 standard library only.
- **Architecture:** Reuse the safe manifest reader; the report is read-only and takes no write lock.
- **Scope:** Only the detection report. No refactor of existing detection.
- **If anything is unclear:** Seek owner review if a contract needs a new record family or gate.

---

## 4. Acceptance Criteria

- **AC-1:** Given fixtures for databases, IaC, Docker and instruction files, when `detect` runs, then each expected item appears with evidence and confidence.
- **AC-2:** Given a workflow with multi-line `run:` blocks and a GitLab `script:` list, when `detect` runs, then every command is reported with its file and line, its text shown only when it meets the display rule of FR-5 and otherwise `[command withheld]`.
- **AC-3:** Given a root-level single-technology repository, when `discover` and the recommended checks run, then their output is byte-identical to before.
- **AC-4:** Given any repository, when `detect` runs, then nothing is written or applied and no secret value is printed.
- **AC-5:** Given implied tools, when `detect` runs, then each is marked found or missing without being executed.

**Done when:**
- [ ] Tests cover each category, evidence, confidence, multi-line CI and the edge cases
- [ ] Usage guide and golden help are updated with the golden diff reviewed by the owner
- [ ] Full suite, privacy scan, Ruff, Mypy and supported-platform CI pass on the exact candidate
