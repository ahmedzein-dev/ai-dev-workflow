# Changelog

## Unreleased

## 1.0.3 — 2026-12-06

- Preserve implementation attribution across renewed approvals. Revision-bound progress, acceptance,
  verification and audit evidence prevent obsolete results from satisfying current gates (UXR-6).
- Discover project components and use declarative technology adapters. Inspect and confirm engineering profiles, including shipped generic guidance.
- Choose Quick, Standard or Deep on the L0–L3 scale. Confirmed profile minimums and the existing approval and verification gates still apply.
- Record project engineering knowledge, including questions, requirements, constraints and assumptions. The interactive approval channel records an unverified operator.
- Document the observed Claude Remote Control recovery: send the slash command alone before sending task details. Combined mobile invocation and hook registration remain unverified in the reported incident.
- Optional or supplemental checks alone do not establish a mandatory acceptance criterion: a check needed for one must be required, run with its full invocation, and declare its known inputs. A current optional result that is failed, blocked or not applicable does not limit the outcome; with only partial optional runs a different subset can refresh the evidence.
- A decision recorded during AUDIT with a required manifest-diff resets the audit record. An engine upgrade requires the acceptance matrix again. A distrusted legacy analyzer baseline cannot be re-established and fails closed under `new`. Plain command checks are not bound to engine code; checks that write non-ignored files are not recorded. Concurrent writers and platform-specific installation were exercised only by CI and a macOS rehearsal. Owner-accepted 2026-12-06.
- Intended for supervised use. TD-19, TD-29 and TD-30 remain open. Pattern-based secret detection, Windows directory durability and mixed-engine concurrency limitations still apply.

## 1.0.2 — 2026-12-02

- First release of the modular engine and its public API (F1.0.3–F1.0.4). Existing workflows and approval gates
  remain available; this is an early supervised-use release, not completion of the Phase 1 `v1.1` milestone.
- State store reliability (F1.0.5): schema-1 validation, explicit migration tooling with preview/backup/rollback,
  task and ACTIVE locks, and safer durable per-file writes. No production schema-2 converter is included.
- Version consistency (F1.0.6): canonical engine version checked against skill metadata, CLI output and disposable
  installation manifests. Release checking requires an explicitly selected version and matching changelog heading.
- The TD-25 security fix from v1.0.1 is retained in the modular engine. Supervised operators must verify approval
  source authenticity at existing gates; TD-19 remains open. Secret detection is pattern-based, including the
  documented U+0085/U+2028 cases (F-9). Multi-file transactions (TD-29), the direct persistence boundary (TD-30),
  mixed-engine concurrency and Windows directory fsync remain limitations.
- Guided first-time setup: `init --discover` proposes a setup with plain-language explanations — the default
  template, checks found from project files, CI commands and records options, with a recommendation and trade-off.
- An existing setup is reused without asking again; `init --discover` lists only its problems.
- `config.json` → `setup` records what was recommended and what the user chose.
- `init` and `init --update` accept `--without-check` and `--add-check`; `init --update --template` changes the
  template when no task is open.
- The `config-only` and `none` exclusions are re-applied in a new clone when a task starts.

## 1.0.1 — 2026-11-22

- Security update TD-25 and two Windows compatibility fixes. See the published
  [v1.0.1 release](https://github.com/ahmedzein-dev/ai-dev-workflow/releases/tag/v1.0.1).
- **Security (TD-25):** a secret-like agent name (`--agent` or `AI_DEV_WORKFLOW_AGENT`), session id (`--session`)
  or check name (`run <task> <name>`) is now refused before anything runs or is written. Before, such a value could
  reach `verification.md` or the local `ACTIVE` pointer before the secret check refused `state.json`, and a
  secret-like session id was stored and accepted. Refusal messages name the field, never the value. Values are checked
  as given and in their JSON form, as `state.json` is. Detection is pattern-based: a credential in a format the scanner
  does not know may go undetected. The scanner can also miss values containing U+0085 or U+2028 in the
  documented cases. The session format check independently disallows those separators.
- **Claude Code hooks:** the session id in a hook payload is treated as untrusted input. An invalid one (secret-like,
  malformed or not text) is never written to `ACTIVE` or the hook log, and inside an active task the edit is denied
  so it cannot bypass the gates. Without an active task the hooks behave as before.
- **Session ids** must be 1–256 printable characters without spaces (Claude Code's UUIDs pass); other values are
  refused with an explicit message. `${…}`, `none` and `null` are still treated as "no session".
- On failure, `new` removes the files it wrote (best effort: a crash or a locked file can still leave them) and never
  removes anything else. `run` now saves `state.json` before rewriting the check block in `verification.md`. Updates
  that touch several files are still not transactional (TD-29).
## 1.0.0 — 2026-11-12

First release.

- `ai-dev-workflow` skill (Agent Skills format) with an 11-stage lifecycle: discovery, dependencies, specification,
  spec approval, planning, plan approval, implementation, testing, fixing, audit, final report.
- Explicit activation only: `disable-model-invocation` (Claude Code), `allow_implicit_invocation: false` (Codex),
  and a first-rule guard plus an invocation check for every agent.
- `workflow.py` engine: guarded stage changes, hash-bound approvals with read-only snapshots, preflight
  revalidation, per-project templates with mandatory / judgment / advisory rules (no numeric limits), recorded check
  evidence with code fingerprints, analyzer baselines, built-in checks, secret scanning, outcome caps.
- Claude Code hooks scoped to the skill: block code edits only for the task started in that session.
- `install.py`: one canonical copy, links or copies per agent, project-level installs, `doctor`, private template
  library.
- Standalone `index.html` guide in English and Arabic, docs, examples, tests and a pre-publish privacy scan.
