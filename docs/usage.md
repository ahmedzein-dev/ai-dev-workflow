# Usage

## Starting a task

Invoke the skill explicitly with your request:

| Agent | Example |
|---|---|
| Claude Code | `/ai-dev-workflow Add saved favorites to the item list` |
| Codex | `$ai-dev-workflow Add saved favorites to the item list`, or choose `ai-dev-workflow` in `/skills` |
| Codex (non-interactive) | `codex exec '$ai-dev-workflow Add saved favorites to the item list'` — single quotes, so the shell does not expand `$ai` |
| Gemini CLI | `/ai-dev-workflow Add saved favorites to the item list` |
| Antigravity | `/ai-dev-workflow Add saved favorites to the item list` |

[compatibility.md](compatibility.md) lists which of these were tested on which versions, and fallbacks.

An ordinary request such as "add saved favorites" does not start the workflow. If an agent loads the skill on its
own, the skill tells it to stop and ask you first.

## First run in a project

The agent inspects the project (`workflow.py init --discover`) and proposes a setup in one short message:

- **Instruction files** it found (CLAUDE.md, AGENTS.md, …) — the standards every agent follows.
- **Specification template** — your default template, if you registered one (`install.py add-template … --default`).
  Without a default it tells you so and lists what it found, or asks you for one; it never picks an example for you.
- **Checks** — commands found from your project's own files (for example `flutter analyze` and `flutter test` from
  pubspec.yaml and test/, scripts from package.json, pytest or ruff from their configuration), each with a one-line
  explanation, plus the commands your CI already runs. You don't need to know them in advance.
- **Saving task records in git** — what `all`, `config-only` and `none` actually do: what is committed, whether a
  clone or another computer can resume a task, what is lost if your computer is, and who can read the records. It
  recommends one, with the reason and the trade-off.

Accept everything, or change any item. Then it runs `workflow.py init`, which creates `.ai-dev-workflow/` and records
both the recommendations and your choices. Nothing else in the repository changes, and later tasks reuse these
settings without asking again. To change one later, ask the agent (`init --update`).

## What happens next

1. **Discovery** — the agent reads the relevant code and asks only what the code cannot answer.
2. **Dependencies** — it lists what it needs from outside (designs, API contracts, decisions). For a missing
   backend contract it writes a message you can forward, then waits: `BLOCKED — Awaiting backend API contract`.
3. **Specification** — it fills your template, checks it (`spec-check`), and shows you the result.
4. **Spec approval** — it asks, for example: *Reply "approve the spec" to approve spec v1 (3f9a1c0e), or tell me
   what to change.*
5. **Planning** — it inspects the code it will change and writes the plan: goal, current behavior, proposed
   solution, affected areas, steps, decisions, edge cases, testing, risks, expected result.
6. **Plan approval** — the same explicit approval, bound to the plan's hash.
7. **Implementation** — only now does it edit code, after `preflight`, one approved step at a time.
8. **Testing and fixing** — it runs the project's checks through the engine and fills the acceptance matrix; failures
   go to Fixing and back.
9. **Audit** — a review of the real changes against the spec, plan and your standards, independent where possible.
10. **Final report** — a one-minute summary, with a status no higher than the evidence allows.

## Reviewing user experience at phase gates

At the scheduled phase gate, the phase reviewer reruns the applicable UX scenarios at the timing in
[Product Experience §7](roadmap/PRODUCT_EXPERIENCE.md#7-usability-scenarios-ux-a-to-ux-e-d-044).
Record each scenario's applicability, outcome quality, user effort, evidence references and limitations.
Label the evidence as measured, estimated, assumed or unavailable, as appropriate. Compare outcome
and effort with an available, applicable baseline. Cite the baseline and explain differences in task,
environment or measurement that limit the comparison. Identify unavailable scenarios and why they
could not run. Mark essential evidence gaps as insufficient or blocked.

Include the open usability register entries and their follow-ups, or record explicitly that there are
no open entries. The product owner uses the evidence to make the phase decision through the existing
[PROGRESS.md](roadmap/PROGRESS.md) review process.

Record evidenced usability problems and complexity regressions in the existing
[usability register](roadmap/PRODUCT_EXPERIENCE.md#10-usability-register). Use its UXR identifier,
problem, evidence, severity, status and follow-up fields. Cite a measurement, an observation from
a named real task, or a user's report. Explain materiality in terms of the affected tasks, user effort,
outcome quality and risk. Hold release while a blocker is open until it is corrected or the product
owner explicitly accepts it and records the rationale, risks and follow-up. Mandatory security,
approvals and verification still apply.

## Approving

Approve in plain words that refer to the document: "approve the spec", "plan approved, go ahead". These are recorded
verbatim with the version's hash. Questions, "looks good but…", or silence are not approvals. If you change your
mind later, any edit to the approved file requires a new approval.

## Changing scope

If the agent discovers during implementation that the approved spec or plan is wrong or incomplete, it stops,
explains the impact, moves the task back, and asks for your approval of the updated document.

## Pausing and doing something else

Say "pause the task" (or ask for something unrelated — the agent pauses first). A paused task places no limits on
any agent. Resume with the skill and the task name: `/ai-dev-workflow saved-favorites`. In Claude Code, do this
also after resuming a session (`claude --resume`): the skill's edit gate is active only once the skill is invoked in
that session.

## Switching agents

Start in one agent and continue in another:

1. In the second agent, invoke the skill with the task name (`$ai-dev-workflow saved-favorites`).
2. It runs `resume`, reads the records, checks `git status` and the task's scope, and runs `preflight` before any
   code edit. Approvals are re-validated against the frozen snapshots, so nothing is taken on trust.

For an independent audit, implement in one agent and audit in another: `$ai-dev-workflow audit saved-favorites`.

## Where things are

```
.ai-dev-workflow/tasks/saved-favorites/
├── spec.md            your template, filled in
├── dependencies.md    what was needed from outside, backend messages, answers
├── plan.md            the implementation plan (frozen once approved)
├── approved/          read-only snapshots of every approved version
├── state.json         stage, approvals, progress, evidence, history (only the engine writes it)
├── verification.md    recorded checks and the acceptance matrix
├── audit.md           findings and how each was resolved
└── report.md          the final report
```

[examples/sample-task](../examples/sample-task) contains a complete, finished example.

## Commands

You rarely need to run the engine yourself; the agent does. For reference:

```bash
python3 ~/.agents/skills/ai-dev-workflow/scripts/workflow.py status            # list tasks
python3 ~/.agents/skills/ai-dev-workflow/scripts/workflow.py status <task>     # one task, with the next step
python3 ~/.agents/skills/ai-dev-workflow/scripts/workflow.py check             # validate all records and engineering references
python3 ~/.agents/skills/ai-dev-workflow/scripts/workflow.py outcome <task>    # highest status the evidence allows
python3 ~/.agents/skills/ai-dev-workflow/scripts/workflow.py detect [--json]   # read-only detection report
python3 ~/.agents/skills/ai-dev-workflow/scripts/workflow.py --help
```

### Detection report

`detect` prints what the repository contains beyond languages and package managers: databases (compose services and
images, client dependencies, migration directories), infrastructure as code (Terraform, Pulumi, CloudFormation or SAM,
Helm, Kubernetes, Ansible), Docker (Dockerfile, compose files, `.dockerignore`, base images), CI (GitHub Actions, GitLab
CI, CircleCI and Azure Pipelines, with every command from `run:` and `script:` blocks and its line), instruction files
(`CLAUDE.md`, `AGENTS.md`, `GEMINI.md`, Cursor rules, Copilot instructions) and the tools these imply, marked found or
missing on PATH. Each item shows its evidence (file and matched key or line) and a confidence: high for an explicit file
or key, medium for an inference from a dependency or command, low for a name match only. Clearly malformed files (tab indentation, no content, unbalanced
Terraform braces) are reported at low confidence with a parse note. Symlinked, oversized or unreadable files are listed
as skipped with the reason (the first 50, then a count). The scanner reads lines, not full YAML, so unusual structure
can be missed or reported at lower confidence.

The command is read-only: it writes and applies nothing, runs no detected tool, and prints only keys, names and
commands, never configuration values.

CI commands are shown only when every token is on a fixed list; everything else is withheld. A command is printed only
if it is plain ASCII and each shell segment (split on `&&`, `||`, `;` and `|`) is `cd` with a fixed path word or starts
with a known build, test or lint tool (npm, yarn, pnpm, pip, pipx, uv, poetry, python and python3 with `-m pytest`,
`-m unittest`, `-m ruff` or `-m mypy`, pytest, tox, go, cargo, make, cmake, mvn, mvnw, gradle, gradlew, dotnet, flutter,
dart, bundle, rake, composer, php, ruff, mypy, eslint, prettier, black; `terraform` fmt, validate, plan or init;
`docker` build, compose config or compose build; `kubectl` apply, get or diff; `helm` lint or template; `git` status,
diff or log). Every other token must be on one of two closed lists: a value-free flag (for example `-q`, `-v`, `--ci`,
`--check`, `--fix`, `--locked`, `--frozen-lockfile`, `--no-cache-dir`; a flag that takes a value is not listed) or a
fixed word or path (for example `test`, `tests`, `build`, `lint`, `check`, `install`, `ci`, `run`, `.`, `src`, `tests/`).
A token is never accepted because it merely looks like a word, a flag or a path, so an argument such as a passphrase, an
identifier or a flag value is withheld. Any uppercase letter, quote, `=`, `:`, `@`, `$`, redirect or other character, any
tool outside the list, or a word such as login, logout, auth, config, secret, exec, publish or token makes the whole
command withheld, as does text containing secret, token, passw, credential, auth, cookie, bearer, login, session, an API
or private key, a `NAME_PAT=` or `...key=` assignment, `--key`, `<<<`, or a password flag of a credential tool.
Multi-line items and `\` continuations are withheld, and a block scalar (`|`, `>`, `|-`, `>-`, `|+`) prints only if
every line of it prints, otherwise the whole block is withheld.

A withheld command shows `[command withheld]` with its file and line, and the tool it implies when that tool is a known
one, so the tool still appears under tools on PATH. Many ordinary commands (`echo`, `mkdir -p`, scripts, custom `npm run`
script names, `Makefile` targets outside the fixed words, anything with an argument value) are therefore not shown. A
file path is printed only in a plain bounded shape without a key-like prefix or a long opaque run, and the file name of a CI file only when it is one of a few fixed
names (`ci`, `main`, `test`, `build`, `lint`, `release`, `deploy` and similar); otherwise it shows as `[path withheld]`. Limits of secret protection, stated plainly: the report is a structure report, not a secret scanner. The closed
vocabulary protects CI command text only. Names and paths of other items (directories, dependency files, migration
folders, image repositories, dependency, service and resource names) come from the repository and are printed as found,
after only masking of URL user information, a check for key-like prefixes and long opaque runs, and the image tag
rules; a short or unprefixed secret-like directory name is therefore printed, in the text and the JSON output and in the
skipped-files list. Withholding hides a CI command, not its existence: its line number, key and file presence, and the
tool it implies, are still reported. Only GitHub Actions, GitLab CI, CircleCI and Azure Pipelines files are read. The
report never reads `.env` or other secret files and never runs anything. Keep secrets out of CI command
lines. Image names and other items carry only keys, names and images: user information (everything before the last `@`)
and digests are removed, and a key-like or long mixed tag is replaced by `[tag withheld]`.

`discover` and the setup
recommendations are unchanged.

## Check evidence and logs

Each check result that started a process records where it ran (`environment`, captured before the run) and a digest of
the complete output. Add `--keep-log` to `run` to also keep the redacted output in a log file outside the project:
`workflow.py run <task> <check> --keep-log`. The task record names the log file and its digests; see `docs/security.md`
(Check evidence and optional logs) for what is recorded, where the log lives and how many are kept (20 per project).
`step <task> <step> done` prints a warning when a step is credited with no files only because an earlier step mark
already took the changes; mark each step as it finishes, or name its files with `--files`.

## Task-state migration and recovery

Existing schema-1 tasks continue unchanged. This version has no production conversion to schema 2, so a preview
reports that no migration is available and does not write to the project. When a future release registers a
conversion, use the matching release's engine and inspect its preview before applying it:

```bash
python3 skills/ai-dev-workflow/scripts/workflow.py migrate <task>
python3 skills/ai-dev-workflow/scripts/workflow.py migrate <task> --apply
python3 skills/ai-dev-workflow/scripts/workflow.py migrate <task> --rollback <backup-id>
```

The preview identifies the affected `state.json`, source and target schemas, and local backup location. Apply
requires an explicit command; it saves the original bytes and a digest manifest under that task's ignored
`.migrate-backup/` folder before replacing `state.json`. Keep the printed backup ID. A retry checks the current
schema instead of applying the conversion again. Rollback restores the exact saved bytes only while the task state
still matches the migration result. If the task changed afterward, preserve the backup and reconcile the records
manually rather than discarding newer evidence. Back up the repository and stop older agent sessions before a
future migration. Do not migrate a live task with a different engine version writing to the same checkout.

The engine uses local task and ACTIVE locks for current-engine record changes. If a lock times out, check whether
another agent is still writing. It automatically clears a lock only when the same-host owner process is provably
dead on supported POSIX systems; on Windows liveness is treated as unknown, so stale locks and temporary files
require manual inspection. A present malformed ACTIVE pointer is reported as an error and
Claude edit hooks deny the affected repository until it is repaired. Do not delete a lock or temporary state file
merely because it looks old: it might be the only recoverable copy.
Task, ACTIVE, engineering and configuration locks use a protected directory in each worktree's
administrative directory. A reserved `.git` path component keeps the lock files out of the Git index
even when a separate administrative directory is inside the checkout.

To switch an existing development workspace, stop every writer using the previous engine first.
Resolve any surviving legacy locks through their documented recovery procedure. The new engine
establishes its lock directory on the first protected operation, leaving project data and historical
migration backups in place. Use one engine version for writes in that workspace. Pause all writers
before moving, deleting or repairing its Git administrative directory.

Each replaced file is flushed and atomically renamed; on supported POSIX systems its parent directory is synced.
Windows does not provide that directory-sync guarantee here. A directory-sync failure after replacement leaves
durability uncertain, so inspect the file before retrying. These guarantees apply per file: updates involving
`state.json`, ACTIVE, snapshots and verification are not one transaction (TD-29). Direct internal persistence calls
remain outside the API identity-validation boundary (TD-30).

### Review an approval in the local terminal

At the specification or plan approval gate, run `workflow.py approve TASK spec --interactive` (or use `plan`). Review the version, SHA-256 fingerprint, and either the full first document or, for a renewal, the amendment delta followed by the changes from the prior snapshot. Enter the displayed confirmation to approve those bytes. A cancelled or stale review requires a fresh decision. Reviews accept regular UTF-8 documents up to 64 KiB and 1,000 lines.

An A1 record reports an interactive CLI and an unverified operator. Local agents can operate a terminal. Verify the source of the owner's decision at the normal review gate (TD-19). Approvals submitted through the existing evidence option and historical approvals without channel metadata are A0.

### Verification after an approved revision

A changed approved spec or plan starts a fresh evidence revision. The original implementation
baseline and historical evidence stay in the task records. Complete the current steps, fill the
current acceptance matrix, run preflight before code edits, and verify and audit the current work.
If the engine reports an interrupted renewal, inspect the records and retry the exact approved
artifact at its existing approval gate. Existing closed tasks stay closed. An active legacy
task may need renewed approval and new evidence. If the engine cannot establish its original
implementation scope from the existing records, preserve those records and use the outcome
the remaining evidence permits. For remaining work, open a linked task with a known baseline.

A `fail_on` policy that includes `new` cannot pass while analyzer issues are reported and no trusted baseline exists.
A check whose configured command needs a shell is shown as invalid and must be corrected with `check` (for example
`sh -c '…'`). A failed run shows its failure kind; "possible environment restriction" means the process was denied by
the environment (sandbox, permissions), not that the code failed. In the acceptance matrix, write `check:<id>` in the
Evidence column of a Passed row that rests on a check. The engine verifies that the check is required, configured and
fresh; it does not judge whether the check proves the criterion, and rows without the token are accepted as before and
listed by `outcome` as not mechanically verified. Documented limits: tokenizing is exact for the supported syntax only
(no shell expansion, globbing or environment prefixes), and the analyzer verdict is verified for the two SDK versions
named in the configuration reference.
A configured optional check that has a recorded result must also be current before the task advances: run it again,
or record it as not applicable or blocked. A run with extra arguments does not refresh an outdated full run; where
only partial runs exist, the latest one is judged, whatever its arguments. A current optional result that is failed,
blocked or not applicable does not by itself limit the outcome, so do not mark an acceptance item Passed on it.
Changing any configured check or its inputs retires the acceptance rows. Commands run without a configured check have
no declared inputs, so only source and approval changes are detected for them.

Run a required check with its full configured command. Extra arguments produce supplemental
results: a passing one does not satisfy the requirement, and a failing one blocks until a full run on the same code
passes or the code changes. A change of engine version makes built-in and parser-based results stale, so run them
again. `--blocked` and `--not-applicable` can be recorded even when a declared input is unreadable. An analyzer
baseline, once captured, is kept and cannot be replaced; a run that fails without analyzer output records none, and a
baseline that an older engine replaced is not trusted. After an engine upgrade, built-in and parser-based checks also
require the acceptance matrix to be recorded again. If a configured check reads additional project-local text files outside the normal
source fingerprint, list them in its optional `inputs` array. Keep paths relative to the
repository. If the engine cannot verify an input or observes changes during execution, it
does not record a fresh success. Untracked external services and transient input changes
between observations can still require a fresh run.

### Evidence that survives a change (F2.5.3)

A check result is never removed by a stage change. When `verification.md` is regenerated on re-entry into TESTING, the check table shows exactly the results that are still fresh; a stale result is left out of the table until the check runs again, and a superseded result is never revived. `run` on a check that already has a current passing result prints a note saying when it was recorded and that the new run is recorded as a new result; it never refuses and never skips the run.

**Acceptance rows stay in place.** Each row is classified from its evidence cell, split on semicolons: a segment is check-backed only when it begins with a valid `check:<id>` reference and holds no judgment word (inspect, inspection, review, reviewed, manual, manually, owner, approved, confirmed, judged, observed); anything else, including a malformed `check:` token, is judgment. A row is check-backed, judgment-based or mixed, and the refusals show the class. This is a convention: the engine makes no claim that a check covers a criterion. If only the code changed since TESTING was entered, re-entering TESTING keeps the matrix: check-backed rows stay as written (their currency is recomputed from the checks at every gate), and Passed judgment-based or mixed rows become Not Verified with their text kept and a marker. If the approvals or the check definitions changed, the matrix, audit and report are archived and reset as before. The archive is for reference only; no command restores it.

**Moving to AUDIT after a code change without a stage cycle.** When the whole-repository fingerprint differs from the one captured at TESTING entry, each Passed judgment-based or mixed row must carry `confirmed-at:<first 10 lowercase hexadecimal characters of the current fingerprint>` (the ten characters shown by `status` and the check table). The refusal names each row and the exact token. Edit the row once you have reconfirmed it against the current code; no new command, rerun or stage change is needed. The token is your attestation. The engine never writes it, never marks a row Passed, and it never stands in for a check, an independent review or an approval. The engine cannot observe when a row was written, so reconfirmation is explicit and bound to the fingerprint; any later code change makes the token stale. Stale required checks still refuse as before.

**Refusals name what changed.** A refusal after a context mismatch names each component that differs (`binding`: approvals and evidence generation; `definitions`: check definitions, configuration and verification inputs; `code`), the number of changed files, up to 20 changed paths, what remains valid and the exact next step. A context recorded by an older engine cannot be compared by component; the refusal says so and names the one FIXING and TESTING cycle needed.

**An approved scope for a check.** `init --update --depends-on ID=PATH[,PATH] [--toolchain ID=TOOL[,TOOL]] [--env ID=NAME[,NAME]] --evidence "<the owner's words>"` lets one check's result stay current while only files outside its dependencies change. The owner's words are stored with the declaration as an A0 attestation (words an agent recorded; not cryptographic proof); a declaration without a matching record is ignored. Only required command checks can be scoped (not built-in or parser checks); a check whose name suggests privacy, security, secrets or a scan needs the whole-tree pattern `**`. `status` states each scope, who recorded it, and what is not verified (tool versions, environment values and ignored or external inputs outside the declaration). Audit and report currency always use the whole-repository fingerprint, whatever scopes are declared. When a declared input cannot be established (a listed tool without metadata, a secret-like or overlong variable value) the result is recorded as what happened but reads `not-established`: it never satisfies a gate, and running the check again cannot resolve it; the refusal says what can.

**Check readiness without writing.** Use `approve TASK spec --check`, `approve TASK plan --check`,
or `decision TASK --check`. The command reports the current stage and missing prerequisites.
Use `discover TASK --repair-index N` for a known invalid stored discovery path on an open task.
Repeat the option to select multiple positions. Supply one `--replacement PATH` per position to keep
a replacement. `decisions present SCOPE --at-gate` records only the displayed veto list
acknowledged in the local terminal.

**Changing or removing an approved scope.** A scope approval is bound to the check's effective command (the tokens that decide what runs). Changing the command makes the declaration not honored (whole-repository scope) until it is approved again with `init --update --depends-on ... --evidence`; renaming the check, changing `timeout_s`, `accepts_args`, trust or other checks does not. A record written before this binding existed is never honored and never converted. To go back to whole-repository scope, give an empty value: `init --update --depends-on ID=` removes the declaration and its record (no owner words are needed when the declaration lists files only; when it also lists `toolchain` or `env` it needs `--evidence`, because the environment checks would be dropped too). `--toolchain ID=` or `--env ID=` removes just that input under a new approval and always needs `--evidence`. Earlier results of the check become stale and are never revived; audit and report currency are unaffected.

**Timeout advisory and the check table.** Before a full run, `run` compares the configured `timeout_s` with the newest five comparable recorded runs (same check and command, full executions only, from at most 20 recent task states) and prints one advisory line when the timeout is below 1.2 times the longest; it never changes the configuration. `check` warns when the check table of `verification.md` lacks a fresh result or shows one that is not the latest or no longer fresh; it edits nothing and runs nothing (entering TESTING again rebuilds the table from the results that are still fresh).

**One execution for several tasks.** `run <task> <check> --also <task2,task3>` executes the check once under the trust gate and records an engine-produced entry in each participating task. Name each task explicitly. A check with a `parser` (an analyzer judged against each task's own baseline) cannot be shared; run it in each task. A paused task may receive the evidence: it is not resumed and its stage, status and the ACTIVE pointer never change. Each task is validated before the run (not closed, valid approvals, same check definition) and again under its own lock immediately before its entry is written; a closed, changed or invalid task, a task marked active that the ACTIVE pointer does not identify (its execution ownership is unestablished), or one with a newer independent result of the check, is excluded and the reason is shown. Tasks may have different approved documents. The command prints a table of recorded and not-recorded tasks and exits non-zero when any task was not recorded or the process was interrupted; `status` shows an incomplete shared run by its run id, and a task without an entry runs the check normally.

**What `status` shows.** Five separately labelled values: retained results consumed (observed, not a saving), eliminated executions (actual), estimated duration saved (an estimate), the measured execution time of runs that executed, and unavailable metrics. An execution counts as eliminated only for a participant of a shared run that did not execute, or a required check consumed under its scoped identity while its whole-repository fingerprint differs. Counters are written only by operations that change a task (entering AUDIT or FINAL_REPORT, `close`, a shared run); `status`, `outcome` and the hooks only display them. `status` also lists the audit records of the task (the hash a delta review names).

**Delta review.** An `audit.md` may carry `**Delta review of:** <hash>` (at least 10 hexadecimal characters of an audit recorded for this task, as `status` shows it) and `**Reviewed changes:** <before>..<after>` (the whole-repository fingerprints, that audit's to the current one, at least 10 characters each). The engine checks that the audit exists for this task, that the hash matches exactly one, that the pair equals the actual change since that audit and that the reviewer is neither an author of the task's steps nor a second pass. A failing delta review leaves the audit requirement unmet; a correct one never lowers the requirement of the depth.

**After an amendment.** Completed-step marks carry over only when the approved plan hash is identical, the producing engine recorded the same `evidence_semantics` marker and each mark still verifies against its recorded checkpoint; provenance is stored in `state.json`. Check results, Passed rows and audit conclusions are never carried over.

**Read-only commands evaluate once.** `status`, `outcome`, `check` and the hooks read the engineering records, the lock-ignore probe, the repository root and approval receipts once per invocation and keep nothing afterwards. Every command that writes or confirms evaluates fresh.

### How checks run

`run` starts each configured check through the engine's process runner: no shell, its own process group (a job object on Windows), standard input closed, output captured in temporary files. When `timeout_s` passes, the whole process tree is stopped, not only the direct child; a background process a check leaves behind after a normal exit is terminated. If the engine cannot confirm that the tree is gone, or an analyzer check's output is longer than the retained limit (32 MiB), the check is recorded `blocked` and never passed. See `docs/security.md` for what the temporary output files can contain.

### Confirm check commands (trust)

A check command runs only after the owner confirmed it on this machine. The first `run` of a new, edited or retargeted command is refused with the exact `trust` command to review it; nothing is recorded. `workflow.py trust` lists every configured command-bearing check as `confirmed`, `new` or `changed` and prints a fingerprint and the complete confirmation form. The owner reads it and confirms exactly what it printed with `trust --confirm <fingerprint> --evidence "<their words>"` (or `--interactive` at a terminal). For a runtime argument or an ad-hoc command, review it first: `trust --check <id> -- <args>` or `trust --command -- <program> <args>`. Every `trust` option goes before `--`; everything after `--` is the command, verbatim. A confirmation covers one effective command and is reused by every task and check that runs the identical command; `trust --revoke <check-id>` removes it. Arguments that look like secrets are never printed in guidance. Channel A0 is words an agent recorded as the owner's and A1 a local confirmation by an unverified operator: neither proves who typed it. Confirmations are per machine and checkout generation. Replacing a checkout or its administrative directory requires a fresh review even at the same path. Legacy path-only confirmations confer no new authority. Programs that a confirmed command starts itself (a wrapper's inner program, anything a script runs) and the contents of executables are not pinned.

### Review engineering depth

Run `workflow.py depth TASK` to see the recommended L0–L3 level, evidence,
uncertainty, recorded resolution and review revision. Record observations
from discovery with `--observe SIGNAL=EVIDENCE`, repeated for each signal,
and `--expect-revision REVISION`. Use `localized`, `bounded`, `contract`,
`data`, `components`, `critical`, `irreversible`, or `unknown`. Cite the
observed impact in each entry. The observation list replaces the previous
list. Unknown impact produces a provisional recommendation and a request for
evidence.

After reviewing the proposed level, record an explicit decision with
`workflow.py depth TASK --resolve L2 --reason "Reviewed contract impact" --expect-revision REVISION`.
If the task changed, review the latest state and revision. These operations
record engineering depth. Document approvals and required checks still run
through the existing gates.

### Evidence for a resolved depth

Add the applicable evidence as labeled fields in the existing spec and plan.
L1 adds **Affected requirements**, **Impact notes** and **Relevant questions** in
the spec. L2 adds **Applicable NFRs** and **Failure cases** in the spec and
**Consequential decisions** and **Diagrams** in the plan. L3 additionally requires
**Design analysis**, **Capacity analysis**, **Failure analysis**, **Security
review** and **Validation strategy** in the plan.

For conditional fields, record actual applicability. For example, `**Diagrams:**
Not applicable — the correction changes no interface or component boundary.`
Unavailable tooling does not satisfy an applicable requirement. When a depth
change requires new content in an approved document, revise it and obtain fresh
approval. A short spec and plan still require approval at L0.

### Questions: next, check, discover and unknowns

`workflow.py questions next [--task TASK]` lists the open questions needed by the task's next approval
gate (SPEC_APPROVAL or PLAN_APPROVAL), highest impact first, grouped by gate. It leaves out any key that is
already answered, derived, assumed or deferred. With a task it applies a qualitative budget from the resolved
depth: Quick shows high impact, Standard adds medium, Deep shows all. High-impact questions for the next gate
are always shown, the hidden count is reported, and `--all` lists them. `questions check` reports
contradictions (one key settled in different ways), questions to ask again because a record they depend on
changed, repeated questions, and questions whose answer was already derived. It never edits a record.

Attach dependencies when asking with `--ref RECORD_ID`; disposing the question records those records'
revisions. A settled key or text can be asked again only with `--because RECORD_ID` naming a changed record.
`questions discover --task TASK` proposes profile topics that the ledger has not asked, scaled by depth
(none for L0, four core topics for L1, all topics for L2 and L3), leaving out topics recorded as not
applicable. Each row carries `core`; `--record` records only the core topics as open questions. The other rows
are candidates: record one with `questions ask` only when it is relevant and the code cannot answer it. `requirements map --task TASK` reports which spec FR items are cited by a REQ source of the form
`spec:TASK#FR-n`. `requirements baseline [--task TASK]` reports whether the requirement baseline is approved
and current; in a project with requirements, the spec can be approved only against a current baseline (see
[engineering records](engineering-records.md#requirement-baseline)), and an unchanged baseline is not approved
again. `trace index` and `trace refs ID` show which records reference which, and `objectives` records business
objectives with success metrics. When an answer belongs to someone else, `questions unknown ID --owner OWNER --option
"LABEL=EFFECT" --recommendation TEXT --revision REVISION` stores the options and prints a ready-to-forward
message; the question stays open until it is answered, assumed or deferred.

### Topics and applicability

`workflow.py topics TASK` is a read-only report of the topics of the confirmed profiles (the generic topics when
no profile is confirmed, or when a confirmed profile is missing, modified or invalid, with the reason). Topics with the
same ID from several profiles are merged and list every source profile. Each topic shows whether it is applied,
not applicable with a recorded reason, or unrecorded. Record a topic as applied with `depth TASK --topic ID` and as not
applicable with `depth TASK --topic-na ID=REASON --expect-revision REVISION`; the reason is required, is checked for
secrets, and the latest disposition of a topic replaces the earlier one (a topic is never both). The record is an optional `topics_na` field of the depth metadata, so older tasks
read unchanged and the report never rewrites them.

For UI work (a confirmed frontend or mobile profile, or affected paths that match their applicability) the design topics
`ui-ux-design`, `visual-interaction-design`, `accessibility`, `interaction-states` and `responsive-behavior` default to
applied, including in Quick. An unrecorded design topic is shown as an advisory in `status`, `spec-check` and `topics`;
it never blocks a gate. The bundled `backend`, `mobile` and `frontend` profiles are proposed by `profiles` when the
repository matches and apply only after you confirm them. Frontend and mobile work records the rendered-result check in
TESTING as a required check kept apart from code tests, as Not Verified or Blocked when no evidence is available. For
discovery interviews, design review (design problems recorded as `design-<n>` questions) and the engineering-partner
presentation lengths, see the skill references `discovery-and-dependencies.md` and `engineering-partner.md`.

### Decision records

`workflow.py decisions create --file adr.json` records a typed ADR as a draft; `decisions edit`, `status`,
`classify` and `delegate` change it at its expected `--revision`. `decisions present set:ID --target
decision:ADR-ID ...` prints the one-screen summary of a decision scope, `decisions list` shows each ADR with an
approval display derived from receipts (and legacy task decisions, read-only), and `decisions interactions`
counts confirmed decision approvals from the receipts. `decisions policy init` writes the delegation policy for the
owner to approve. Decision approvals refuse incomplete, unproposed, delegated or must-conflicted members. Details:
[decisions.md](decisions.md).

When a REQ, CON or ASM record that an ADR names changes, the ADR reads `needs re-evaluation` (derived, never stored)
and cannot be approved until `decisions reevaluate ADR-ID --expect-revision REVISION --reason TEXT` records the
current digests; the ADR is then approved again.

### Decisions cited by a plan

A plan cites a decision by writing its canonical ID (`ADR-0007`) anywhere in plan.md. `plan-check` refuses a
non-canonical ADR-like token (`ADR-7`, `ADR-00007`), a cited ADR without a record and more than 64 distinct cited
ADRs, and its JSON lists each cited ID once under `decisions` with its status. `approve TASK plan` (and
`--interactive`) refuses the plan, recording nothing, until every cited ADR is approved and current (or delegated,
listed at a gate under the current approved policy, with a current basis); the refusal names each ADR, its reason
and the next command, so present the decision set with the plan and have the owner approve both, decisions first or
in the same message. The plan approval records the bound ADR revisions.

For an active task, a later change to a bound ADR (or to a record its basis names) makes the approved plan not
valid, and a change to a REQ mapped to the task (its `source` cites `spec:TASK#FR-n`) after spec approval makes the
approved spec not valid, even when the requirement baseline is approved again. `status`, `check`, `preflight`,
`step`, the stage gates and the edit hook stop with the reason and the renewal path: approve the decision (or the
baseline) again, move the task back with `stage TASK PLAN_APPROVAL --reason TEXT` (or SPEC_APPROVAL), and renew the
approval with the owner's words. Closed tasks are never re-evaluated.

```bash
workflow.py staleness [--task TASK] [--json]   # read-only: decisions needing re-evaluation, approvals that lost validity
workflow.py amendment TASK plan [--json]       # read-only: what renewing the plan (or spec) changes
```

`staleness` lists, ordered by ID, the ADRs that need re-evaluation with their changed records and the other ADRs that
reference them, the active tasks whose spec or plan approval lost validity with reasons and next commands, active
tasks whose bound baseline advanced without a mapped change ("baseline advanced from version N to M; no requirement
mapped to this task changed"), and any record family or receipt that cannot be read, as unavailable. `amendment`
previews, before a renewal, the plan steps, acceptance-matrix rows (AC, EC and DW IDs), FR IDs and cited ADRs that
were added, removed or changed against the verified prior snapshot, and the step progress, check results and matrix
rows the renewal archives and resets ("no text change; evidence retained" when the bytes are identical). The
interactive review prints the same delta before the diff, and the approval result and its history entry record it
(at most 64 IDs per list). No evidence is carried over or restored.


### Profile minimums

Use `workflow.py depth TASK --affected-path PATH --topic TOPIC --expect-revision REVISION`
to add observed paths and relevant profile topic IDs. The task retains those
observations. The report shows the ID, supporting scope and level of each
matched rule. The highest mandatory level governs resolution. Advisory rules
appear as warnings. Review and confirm profiles again if a selected profile
changes or becomes unavailable.

Checks also consider known task changes and the prospective edit path when the
Claude pre-edit hook provides it. Record planned scope and relevant topics before
review so the recommendation reflects them early.

### Baseline pull request record checks

The repository's task-record workflow checks the pull request merge candidate using
`check` and evaluates `outcome` for tasks changed from the common ancestor. It compares
both branches with that ancestor, including task approval snapshots, recorded
steps and evidence history. Open tasks can remain open with unfinished work.

If comparison refuses, use the named task and section to inspect both worktrees
with `status`, `check` and `outcome`. Keep both branches while reconciling through
the workflow. Record any required decision or renewed approval through its normal
command and rerun the comparison on the revised candidate. CI reports digests and
leaves the task files untouched. This check runs in ordinary candidate CI.

### Source and publication contract

A source-v3 observation combines two independent projections over the exact union of material paths.
The worktree supplies existence, file class, executable class, exact bytes or link target and Git-normalized
regular content. The index supplies membership, mode, stage-zero object and intent. Conflicts, unsupported
index flags, uncertain reads and changed or unestablished submodules block evidence. An unchanged index
and working tree survive a content-equivalent commit. Staging an untracked file changes membership even
if its bytes are identical. Records and installed skill copies are excluded from source identity.

Whole checks use both projections. An owner-approved scope selects paths from both. Check definitions,
declared file inputs, invocation, applicable tool and environment observations, task generation and
latest result remain separate. Set `revision_input` to `head` for a command consuming the current revision. Use
`unestablished` for known dependencies that cannot be captured. Direct Git invocations are restricted
to exact path membership checks and HEAD resolution for reusable verification.
For `git ls-files --error-unmatch -- PATH ...`, every argument must be an individual material
index entry inside the approved scope. A directory can match excluded descendants. Use literal
file names instead. Prior membership results need a new check under the exact-entry contract.
A clean regular file must agree with its staged blob or be confirmed by Git normalization.
Shared checks compare each participant's source, permission and governing inputs again before
recording its result. A changed participant can be refused independently.
History, ignored inputs, remote state, external tools or external files beyond the supported observation
must be explicitly treated as unestablished. No source fingerprint proves arbitrary command hermeticity.
Historic identities remain available as recorded. A legacy digest cannot establish a v3 comparison.

Decision publication compares the observed source and governing records, including applicable engineering
records, with the evaluation inputs under the current checkout and writer authority. The decision point
is the final validation immediately before the guarded state change. Cooperative writers use the engine
locks. A filesystem editor can change inputs after observation or change and restore them between reads.
This is endpoint validation, with no atomic snapshot of external activity.

### Interrupted record publication

The checkout generation and held lock tokens guard record changes, including destructive operations.
A changed destination or record revision requires reloading. Replacements are durable per file where
directory sync is available. ACTIVE and task state can still diverge after a crash. Stop writers and
inspect the task status and ACTIVE selection before resuming. If a pause was interrupted and the task
is still active with no pointer, restore the configured privacy policy first, then resume the intended
open task explicitly. Never restore ACTIVE for a closed task. If the pointer names another active task
or the task state is unreadable, preserve both for reconciliation. Do not delete an uncertain lock.

For a records policy update, stronger protection is installed before the config change. Old protection
is removed only after the new policy is saved. An interrupted update can leave a stricter exclusion in
place. Reapply the intended explicit update after checking the index, common exclude and linked
worktrees. Missing policy or a tracked private destination needs reconciliation before writing.
Ignore rules control ordinary Git visibility. Only filesystem permissions and access policy can protect
against other readers. Externally changing the rules during a write can briefly expose a temporary
name. Both the temporary and final names are checked before private bytes and before replacement.
