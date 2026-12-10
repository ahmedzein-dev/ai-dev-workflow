# Changelog

## Unreleased

- Process runner (F2.5.2, TD-11, TD-12): checks run through `aidw/infra/process.py` `run_process` (contract C5). A timeout now stops the whole process tree (process group, or a job object created suspended on Windows), standard input is closed, output is captured in temporary files so a verbose or blocked program can no longer hang the run, retained output is bounded (32 MiB, a SHA-256 covers all of it) and a background process left after a normal exit is terminated. A containment or cleanup failure and truncated analyzer output are recorded `blocked`, never passed. `core.checks.execute` keeps its four-value contract (truncated output is an error there); `execute_detailed` and the `.result` of its return value carry the structured fields. No command, option or help text changes.
- ADR citation detection also scans a normalized copy of plan.md (zero-width, word-joiner, byte-order-mark and soft-hyphen characters removed, then NFKC, which folds full-width letters and thin or ideographic spaces; tab is a separator): a token found only there is a non-canonical `plan-check` problem and is never cited or bound. Citations still come only from the text as written.
- Decision-aware plan gates and staleness (F5.3.1, F5.3.2): plans cite decisions by canonical ADR ID (`ADR-0007`); ADRs record an engine-owned `basis` (a per-record content digest of every REQ, CON and ASM they name) and `reevaluations`; new `decisions reevaluate`, read-only `staleness [--task T] [--json]` and `amendment <task> spec|plan [--json]`; `plan-check` JSON gains `decisions` and plan approval records an additive `decisions` binding (ID, revision, class, receipt scope and version); the interactive review and the approval result show the amendment delta of a renewal. Behavior changes: `plan-check` (and so entry to PLAN_APPROVAL) can report ADR citation problems (a non-canonical ADR-like token, a cited ADR without a record, more than 64 cited ADRs); `approve <task> plan` and the interactive approval are refused, recording nothing, unless every cited ADR is approved and current (or delegated, listed at a gate under the current approved policy, with a current basis); an approved plan of an active task loses validity when a bound decision changes, is no longer valid or cannot be read, or when its approval predates decision binding and its snapshot contains an ADR ID; an approved spec of an active task bound to a requirement baseline loses validity when a REQ mapped to the task changes, is added or is removed, or when the bound baseline version cannot be verified (the `requirements map` note changes accordingly); an ADR whose named record changed reads `needs re-evaluation` (derived, never stored; an explicit needs-re-evaluation status reads the same) and cannot be approved until re-evaluated; supplying `basis` or `reevaluations` is refused; an ADR recorded before this change (including one already approved under P-B) that names REQ, CON or ASM records has no basis and reads `needs re-evaluation`, and is not eligible, until `decisions reevaluate` records it; the derived display value for a stored needs-re-evaluation status is now `needs re-evaluation` (was `needs-re-evaluation`); ADR-like tokens with Unicode dashes, no-break spaces or non-ASCII digits, or wrapped in `_`, are recognised and reported as non-canonical; a plan approval whose `decisions` binding differs from the ADRs its frozen snapshot cites is not valid. Closed tasks, receipts and the receipt schema are unchanged. See `docs/decisions.md`.
- Requirement graph and baseline (F2.7.3, F4.2.1, F4.3.2, F4.3.4): `trace index` and `trace refs`; `objectives` for business objectives with success metrics; `--target`, `--target-basis`, `--ref`, `--unref` and the `--expect-revision` alias on `requirements`; derived `target_status` (approved only while the requirement baseline receipt is current); `requirements baseline`. Behavior changes: `check` now reports dangling engineering references, spec citations to missing FR items and unreadable record files as errors, and in feature mode `approve <task> spec` is refused unless the requirement baseline is approved and current when the project has requirements.md or a baseline receipt (a current baseline is reused; the approval records the bound version and is re-verified under the engineering lock while it is written). requirements.md is bounded by the existing approval review limits (64 KiB, which receipt validation also enforces, and 1,000 lines from the review; roughly 125 requirements, an estimate) and by the review's character rule, with a write-time refusal and an exact `requirements edit` resolution instead of a late block.
- Decision records and decision approvals (F5.1.1, F5.1.2, F5.2.1, F5.2.2, F5.2.3, F5.5.2): new `decisions` command (`create`, `edit`, `status`, `classify`, `delegate`, `list`, `show --details`, `present`, `interactions`, `policy init`) for typed, revision-guarded ADRs with alternatives, criteria (weights only with owner approval), typed and sourced claims and numbers, a fixed lifecycle, D-023 classification, a delegation policy approved through the existing baseline scope, and append-only requirement conflicts. `approved` is never stored; it is displayed only while a receipt covers the ADR's current bytes. See `docs/decisions.md`.
- Behaviour change for `engineering-approvals` `decision:` targets (F2.7.2): review and confirmation now refuse the whole scope, publishing nothing, when any ADR is not classified consequential, not in status proposed, missing a required field, holds an invalid claim, number or unapproved weight, or has an open conflict with a `must` requirement or a conflict naming a missing requirement. The check runs again under the publication lock. ADRs approved earlier keep their receipts and status but cannot be re-approved until eligible. The F2.7.2 tests now use eligible ADR fixtures. Review JSON for decision scopes gains a `presentation` field (all existing keys kept) and the interactive review prints that one-screen summary before the unchanged snapshots. Baseline and design scopes, the receipt schema and channels are unchanged.
- ADR records may now be written with the statuses draft, proposed, under-discussion, rejected, deferred, superseded and needs-re-evaluation; `approved` (and `as-is` for ADRs) is still refused. CMP and DGM are unchanged.

- Questions engine (F4.1.2, F4.1.3, F4.1.4, F4.4.1, F4.4.2): `questions next` (next-gate selection with a depth-scaled budget), `questions check` (contradictions, re-ask triggers, repeats, derivable answers), `questions discover` (profile topics scaled by depth), `questions unknown` (ready-to-forward messages for owned unknowns) and `requirements map`. `ask` accepts `--ref` and refuses a settled key or text unless `--because` names a changed record.

## 1.0.4 — 2026-12-08

- Fix TD-32: a check command that needs a shell (`cd app && flutter test`, pipes, redirects, `$VAR`, a leading `NAME=value`, or a shell builtin such as `cd`) is refused instead of being run as a stand-alone program that ignores its arguments and exits 0. The refusal happens at `init`, `check`, `run` (including ad-hoc commands) and in the gates, a wrapper such as `env -u X cd x` or `timeout 5 cd x` is treated like the builtin, the script of `sh -c` must be one quoted string, a wrapper word is accepted only in a fixed grammar (`env [-i] [-u NAME] [NAME=value]`, `nice [-n N]`, `timeout DURATION`, and bare `nohup`, `time`, `exec`, `sudo`, `xargs` and similar) and any other wrapper option, wrappers that take their own argument first (`flock`, `chroot`, `eval`, …) and any `env` word containing `=` are handled or refused instead of guessed, an explicit shell is still scanned for unquoted operators (`sh run.sh && flutter test` would never run its second command), non-string commands are reported instead of crashing, and names the remedy (`sh -c '…'`, `bash -c`, `cmd /c`). A new leaf module `core/command.py` holds one tokenizer used by validation and execution. On Windows the command is split without POSIX backslash handling, and a `.bat`/`.cmd` first word is refused when an argument contains cmd.exe metacharacters. Configured checks that are now invalid report state `invalid` and cap the outcome.
- Fix TD-33: `parser: dart-analyzer` accepts output only when it is recognized, complete and consistent with the exit code. It parses both Flutter and `dart analyze` line orders and paths with spaces, requires a summary line, compares the issue count with the parsed lines, and compares the exit code with the table measured on Dart 3.14.0 and Flutter 3.50.0 (the table follows `--[no-]fatal-infos` and `--[no-]fatal-warnings` in the command). Lines over 2000 characters are not parsed (bounds the cost of hostile output), extra `run -- …` arguments are part of the options read, a signal, timeout or missing exit code fails closed, and `--baseline` records nothing from output it does not accept.
- Failed or could-not-run results carry a `failure_kind` (`exit-nonzero`, `not-executable-or-not-found`, `signal`, `timeout`, `could-not-start`) and a `possible-environment-restriction` hint; `run` prints it.
- Acceptance-matrix evidence may cite `check:<id>`. A cited check must be a configured required check with a fresh full-invocation pass, or the row cannot support the outcome. Rows without the token, including legacy and manual rows, stay accepted and `outcome` lists them as not mechanically verified (a note that does not change the status).
- New `enumerated-conditions` judgment detector flags a requirement that lists three or more numbered conditions so each gets its own ID (verified on the FlutterOps FR-50 text). It is lightweight and does not parse prose.
- Tests: new fixtures of real analyzer output (`tests/fixtures/analyzer/`), Windows process tests (run on `windows-latest`), and baseline-proof tests that fail on the v1.0.3 behavior. In `test_evidence_and_outcomes.py` the fake analyzer outputs gained summary lines and `tests/golden/outcome.txt` gained the unvalidated-evidence note; no assertion was weakened.
- Known limitations (owner-visible, no remediation task opened): the analyzer exit-code table is measured on Dart 3.14.0 and Flutter 3.50.0 in the human format only, and other SDKs or `--format=machine` fail closed; the tokenizer covers the documented syntax only (no globbing, `$'..'` or environment-prefix modelling), wrappers are accepted only in a fixed grammar and every other wrapper form is refused; shell builtins outside a wrapper chain that are not in the builtin list (`export`, `exit`, `source`, `set`, `.`) are not refused; Windows mode does not scan `-c` scripts behind a wrapper; `check:<id>` validation proves that a fresh required check passed, not that it proves the criterion; historical results recorded before this release cannot be re-evaluated. TD-19, TD-29, TD-30 and TD-31 remain open.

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
