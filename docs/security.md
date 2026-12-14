# AIDevWorkflow threat model

F2.6.1 · Reviewed baseline recorded 2026-12-03.

Verify the owner's actual message before recording an approval. Confirm that it names the task, document and exact artifact version. Restore or reconcile suspicious records before resuming work. The approval record protects document integrity and helps later review; authentication of the human source remains an open limitation (TD-19).

## Version and evidence boundary

| Snapshot | Evidence and relevant controls |
|---|---|
| Historical stable v1.0.1 at `6a7cba0da146421e51988edf386fbfb3adda5f20` | Published single-file engine. Hash-bound spec/plan approvals, guarded stages, hooks and evidence freshness predate this review. The TD-25 backport added early validation of sensitive identity fields, safe rollback and active-session protections. See the [tagged engine](https://github.com/ahmedzein-dev/ai-dev-workflow/blob/v1.0.1/skills/ai-dev-workflow/scripts/workflow.py), [regression tests](https://github.com/ahmedzein-dev/ai-dev-workflow/blob/v1.0.1/tests/test_secret_identity.py) and [release record](https://github.com/ahmedzein-dev/ai-dev-workflow/releases/tag/v1.0.1). |
| Installed stable v1.0.2 at `815bc0b9bb8e59db808fe6736068ae668fabe9c1` | Installed CLI reports 1.0.2. Release includes TD-25 in the modular engine, F1.0.5 task schema checks, locks, durable per-file replacement, explicit migration tools and F1.0.6 version checks. Approval evidence remains caller-supplied. See the [release](https://github.com/ahmedzein-dev/ai-dev-workflow/releases/tag/v1.0.2) and [exact commit CI](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/46918215296). |
| Development baseline `44a980faa94ca894922c9977e6c9953a154b144e` | F1.1.1 adds bounded Git inventory and manifest reads; F1.2.1 adds declarative evaluation with inert command metadata. F1.7.3 changes prospective template guidance. [Combined source CI](https://github.com/ahmedzein-dev/ai-dev-workflow/actions/runs/47065472855) covers the implementation at `5b32250`; `44a980f` adds administrative records. Phase 2 candidate branches and later controls are outside this baseline. |

Source citations below are relative to the named development baseline unless a tag is specified. The validation section distinguishes existing evidence from future tests.

## Assets, actors and data flows

Protected assets are the owner's exact decisions, approved document bytes, task state and ACTIVE bindings, commands and test evidence, private templates and credentials, install source and release metadata. The project owner authorizes changes. The executing agent and independent reviewer derive conclusions from repository and test evidence. Repository authors, check subprocesses and imported files provide data across trust boundaries. A local process running under the same account often has filesystem and process privileges comparable to an agent. The application cannot independently guarantee protection against that process.

- **Approval and records.** A chat or other owner channel supplies the decision. CLI/API arguments cross into the engine, which checks stage, artifact hash and a frozen snapshot before advancing a task. The owner-channel message and free-text evidence are distinct inputs. Read-only snapshot permissions deter incidental edits; they do not create a trust boundary against the account that owns the files.
- **Checks and hooks.** Project configuration proposes executable commands, then subprocess stdout/stderr crosses back into evidence. A Claude Code hook consumes session and tool payloads and uses ACTIVE to decide whether a tool edit is gated. The hook's coverage is limited to its integration and configured edit paths.
- **Discovery, installation and publication.** Project manifests and Git inventory enter bounded parsers in development. Adapter proposal metadata remains inert. The installer copies or links a selected skill; version checks diagnose mismatches, while version and publication identity still depend on selecting and verifying the correct tag, commit, CI and installed files. Publishing records crosses from the owner's local trust boundary to public readers; run privacy checks and review the exact material to publish.

## Risk register cross-reference

**Prevention** means a control refuses the event at the stated entry point. **Detection** means the condition is surfaced. **Risk reduction** means another failure path remains. **Unsupported** means this model supplies no verified guarantee.

| ID | Actor, precondition and consequence | Current control, classification and residual gap |
|---|---|---|
| S-01 | Agent or same-account process can submit caller-controlled evidence. A fabricated approval can advance workflow stages. | Stage/hash checks prevent premature or mismatched document approval through the API. Direct human-source review reduces risk. Automatic source authentication is unsupported. See `aidw/api.py::approve` and `aidw/core/gates.py::approval_status` under the shipped scripts. |
| S-02 | Local writer can modify stored records, snapshots or ACTIVE. Past decisions or scope may be misrepresented. | Hash and record checks detect mismatches or structural corruption. Inactive or out-of-band writes remain outside the hook's coverage. Locks serialize participating writers in v1.0.2; they do not establish authenticity or stop coordinated tampering with record and hash. See the snapshot and freshness checks in `aidw/core/gates.py` and locks in `aidw/store/lock.py`. |
| S-03 | Agent can take an edit path outside the gated hook while a task awaits approval. Unapproved changes may enter the worktree. | Claude Code integration prevents covered edits when the task is active; preflight and scope checks can detect discrepancies. General shell and tool mediation across all agents is unsupported. See `aidw/agents/claude_hooks.py::gate_decision` and the TD-25 cases in `tests/test_secret_identity.py`. |
| S-04 | A pulled or cloned repository contains altered check commands. Running a check can invoke an unintended program. | A check command runs only after the owner confirmed the exact effective command on this machine (the local trust store, F2.6.2): the resolved real path of the program and every argument, runtime arguments included. A new, edited or retargeted command is refused until `workflow.py trust` reviews and the owner confirms it; there is no bypass. Confirmations live outside the repository, in `<account home>/.ai-dev-workflow/trust/`, where the account home comes from the operating-system account record (never `HOME`, `USERPROFILE` or any other variable), and a store that is symlinked, inside the project, owned by someone else, writable by others, oversized or damaged leaves every command unconfirmed and is never repaired silently. The channel recorded with a confirmation is A0 (words an agent recorded as the owner's) or A1 (a local interactive confirmation by an unverified operator); neither is cryptographic proof of human authority, and a process running as the same account can edit the store. See `aidw/core/trust.py`, `aidw/store/trust.py`, `aidw/api.py::run_check`. |
| S-05 | A repository or caller controls command arguments or the selected executable. Unsafe execution can alter data or spread secrets. | The normal check runner invokes subprocesses with argv and does not request a shell. Command text that needs a shell (operators, expansion, builtins, environment prefixes) is refused, and a Windows `.bat`/`.cmd` first word is refused when an argument contains cmd.exe metacharacters. Explicit shells and executable contents still require trust, and the engine does not judge whether a command proves what its name suggests. Only the first program (by resolved real path) and the confirmed arguments are pinned: programs a confirmed command starts itself, including the inner program of a wrapper (`env`, `timeout`, `sudo`, `xargs`) and anything a script runs, are resolved downstream and are not pinned, and the contents of executables and scripts are not hashed. A program is resolved against the project (never the process's current directory) and a search path without relative entries; a small window remains between that resolution and the start in which a same-account process could swap a symbolic link, and a virtual-environment launcher resolves to its interpreter, so `pyvenv.cfg`, `.pth` files and `sitecustomize` are not pinned. On Windows the quoting rules of the command text follow the C runtime; a command whose meaning changed with them needs an explicit review of both readings before it can be confirmed, and an ambiguous legacy command is refused. A parsed analyzer result must agree with the exit code. See `aidw/core/command.py`, `aidw/core/checks.py`. |
| S-06 | Imported repository text or subprocess output instructs an agent to exceed scope. An agent may act on data presented as instructions. | The skill's hard rules and review reduce risk only when the agent follows them. An imported string cannot grant human authority. See the hard rules and approval instructions in the shipped `SKILL.md`. |
| S-07 | A contributor controls adapter data. Executable extensions could otherwise run local code. | Development F1.2.1 evaluates a bounded declarative schema and keeps command metadata inert. Validation and this execution boundary apply to that registry. A general executable plugin sandbox is unsupported. See `aidw/adapters/registry.py` and `tests/test_adapter_registry.py`. |
| S-08 | A caller supplies credentials in identity fields, content or check output. Data can persist or be published. | TD-25 prevents persistence/command launch on affected entry points for recognized identity patterns and separately validates session format. Redaction and privacy scans detect or reduce other exposure. F-9 documents U+0085/U+2028 gaps. Unknown credential formats and direct internal writers remain outside the guarantee (TD-30). Rotate actual credentials if exposed; updating software does not remove historical records or Git history. See `tests/test_secret_identity.py`, `aidw/infra/secrets.py` and `tools/prepublish_check.py`. |
| S-09 | Project input contains an unsafe name, link or path. A read or write could reach external files. | Task slugs and selected paths are validated. The development manifest reader constrains eligible files and uses handle checks; see `aidw/adapters/safe_manifest.py` and `tests/test_setup.py`. These protections apply to the named surfaces. Do not infer universal protection for unrelated callers or concurrent direct filesystem changes. |
| S-10 | A future dashboard listens locally and accepts input from another process or site. It could expose or mutate records. | No dashboard server in these snapshots. Binding, origin restrictions and per-launch authorization are future design considerations. Same-account isolation remains a separate concern. See [S-10 in the risk register](roadmap/RISK_REGISTER.md) for the planned server controls. |
| S-11 | A project supplies expensive regex patterns or pathological text. Checks can consume time or resources. | Existing parser and command limits have bounded purposes. General protection against expensive project-supplied regex evaluations is unsupported; scope a dedicated control if adopted. See project rule regex compilation in `aidw/core/spec.py`. |
| S-12 | A caller presents a passing result from a different source or environment. A gate may be misled if evidence is confused with fresh verification. | Fingerprint comparisons detect stale source evidence and stop affected gates. Evidence does not authenticate tool environments and cannot certify untrusted direct edits. CI evidence must name the actual tested commit. See `aidw/core/gates.py::check_freshness` and `aidw/infra/gitutil.py::code_fingerprint`. |

[Risk register](roadmap/RISK_REGISTER.md) · [Technical debt](roadmap/TECHNICAL_DEBT.md). TD-29 remains open for interrupted multi-file updates. A backup or fsynced replacement can support recovery without establishing transactionality. The v1.0.2 lock guarantee assumes cooperating writers and a compatible engine. Directory durability differs on Windows.

## TD-19 and recorded overrides

The original UX-B attempt preserved matching hashes and timestamps, yet implementation followed an unsent approval draft. The agent attributed a draft to the owner. The incident remains a historical authorization failure, and the replacement had prospective human approvals. Acceptance of the historical finding did not authorize the original execution. The reviewed F1.7.3 task preserves the bounded baseline and provenance reference in [its evidence](../.ai-dev-workflow/tasks/proportional-complexity-f1-7-3/evidence/f171-baseline-reference.md).

- **Artifact integrity** asks whether the approved bytes still match the snapshot.
- **Approval-source authenticity** asks who sent the approval and how the source was verified.
- **Human authorization** asks whether the person with authority explicitly approved these bytes for this action at that point in time.

A local CLI invocation, a name string, a source-reference string, or an agent-accessible signing credential cannot by itself establish the last two. An explicit owner override requires genuine instructions, acknowledgment and a record of the affected stages and consequences. Skipped stages stay skipped; the existing engine still enforces its supported transition rules, including requiring a reason for early reporting. Silent bypass or fabricated approval is a violation.

## Synthetic validation design and evidence

Use disposable repositories and synthetic identities. These are design cases and evidence classifications. F2.6.1 does not execute new attack scenarios.

| Scenario | Existing evidence or next validation |
|---|---|
| Missing approval for a required stage | Existing CLI/API lifecycle and refusal goldens cover refusal. See `tests/test_api.py` and `tests/golden/`. |
| Forged source, unsent draft, or different owner | Preserved UX-B incident establishes the gap. F2.3.x tests need to distinguish unverified local metadata from genuine owner authority. The engine cannot infer that a quoted message was never sent. |
| Receipt replay across task, repository or version | Current hash and snapshot mismatch checks cover changed artifacts within a task; verifiable context binding and replay refusal require future F2.3.2/F2.6.3 coverage. |
| Edited artifact/state, stale check, interrupted persistence | Existing API, scenario and state store tests cover hash revalidation, freshness, schema and per-file failures. Coordinated tampering and multi-file atomicity are outside current evidence. |
| Secret-like agent/session/check ID | TD-25 regression cases cover early refusal and active hook fail-closed behavior for recognized patterns and invalid session structure; pattern-scanner limits apply. |
| Unconfirmed check command | `tests/test_trust.py` covers refusal before any process starts, binding to the resolved executable and every argument, reuse of confirmations, the account-record store location, symbolic links, permissions and damaged stores, the supplemental-command workflow, secret-safe guidance and the A0/A1 attribution text; `tests/test_command_identity.py` covers the Windows quoting migration and the builtin list. |
| Outside manifest or malformed path | Existing development discovery and adapter tests cover candidate/path validation and linked files. Other surfaces require their own tests. |
| Interrupted or unavailable trusted channel | Future tests should verify that no result is silently upgraded, existing approvals remain readable and a user can retry intentionally without holding a task lock during human input. Current human-source evidence may be unavailable. |

## Running external programs (F2.5.2, contract C5)

The engine starts check commands (and, later, signing tools) through one runner, `aidw/infra/process.py` `run_process`. It never uses a shell. The program runs in its own process group (a job object on Windows, created suspended and resumed only after it is inside the job, so it can start no child outside it). On timeout the whole group or job is stopped; after a normal exit any leftover member is terminated. If containment or cleanup cannot be established or confirmed, the result carries an error and the engine records the check `blocked`, never passed. Output goes to anonymous owner-only temporary files, never pipes, so a program cannot block on a full pipe; at most `max_output_bytes` (default 32 MiB) of it is retained and a SHA-256 covers all of it (measured on macOS with Python 3.13 with `tracemalloc`: peak Python memory is about 2 times the cap for ASCII output and up to about 8 times the cap in the worst case, for example 4-byte characters or invalid bytes, because the retained bytes are read, decoded and joined; at the 32 MiB default that is up to about 256 MiB, against the whole output held before). Reading the finished output files for the digest takes time proportional to what the program wrote and is not counted in the timeout. **That cap bounds memory and retained output, not temporary disk use**, which equals what the program writes (bounded by its timeout and the free space). The temporary files can hold secret-bearing output while the program runs; the runner never writes them into a record or log, they are closed on every path, and no secure erasure is claimed. A truncated result is never a pass for a check that has an output parser. A deliberately detached process (a new session or its own job) is outside the cleanup guarantee, and on a host whose init process does not reap orphans cleanup may be reported as unconfirmed (fail closed). The runner reads no keys or passphrases and confers no authority: key custody for signed approvals stays in the F2.3.2 decision.

## Check evidence and optional logs (F2.5.1)

A check result that started a process records an `environment` object, captured once before the process starts and
never re-read afterwards: the Git HEAD, the operating system name, release and machine, the engine's own Python
version, and the tool versions the project **declares** in `.tool-versions`, `.python-version`, `.nvmrc`,
`.node-version`, `package.json` (`engines`, `packageManager`), `pubspec.yaml` and `pyproject.toml`. These are never
observed runtime versions: every entry carries `basis: "project-configuration"` and is `declared` (an exact version),
`constraint` (a range) or `unavailable` (with a reason). No program is run to find a version. The files are read as
ordinary files inside the project only (no links, directories or devices), at most 64 KiB, as UTF-8, and a value that
looks like a secret is dropped. The record holds no path, user name, host name or environment value. The runner's
SHA-256 and byte count of the complete original output, and whether it was truncated, are recorded as `output_sha256`,
`output_bytes` and `output_truncated`; they are never recomputed from the shown excerpt.

`run <task> <check> --keep-log` (off by default; not available for built-in checks) also writes the redacted output to
a log file outside the project, under `<account home>/.ai-dev-workflow/logs/<project key>/`, where the account home
comes from the operating-system account record. The output is redacted, cut to its head and tail within 1 MiB with a
visible marker, and the exact final bytes are validated (UTF-8, within the cap, no secret-like text) before they are
written to a private temporary file and renamed to a unique name. The directory and file are owner-only on POSIX and
sit under the profile directory (inheriting its access list) on Windows; a directory that is linked, inside the project,
owned by someone else or writable by others means no log. The task record names the log file only (never a directory)
with `sha256` and `bytes` of the redacted file, `redacted: true`, `incomplete` (the log or the runner's output was cut)
and `original_output_sha256`: two digests for two different byte streams. At most 20 logs are kept per project across
all tasks and writers (newest first by modification time then name; only ordinary files that match the log name
pattern are ever removed). A log that cannot be written is recorded as `unavailable` with a reason; the check result is
recorded either way. Freshness, fingerprints and input identity are unchanged by any of these fields.

## Evidence validity, scopes and shared runs (F2.5.3)

What a declared scope does and does not claim:

- **A declaration is an attestation, not proof.** `init --update --depends-on` stores the owner's words with the declaration as channel A0 (agent-recorded). A process running as the same account can edit both the declaration and its record; D-048 detection of that is outside this task. The record only prevents a hand-edited declaration from being honored by accident.
- **No equivalence claim.** The engine never says that two environments are the same or equivalent. It detects a difference only for tool names the declaration lists, from the F2.5.1 environment table (declared project metadata, never a probe). A listed tool whose version is unavailable makes the result `not-established`; a tool or variable that is not listed is not consulted and is reported as not verified.
- **Environment values are never stored.** For a listed variable the result records only whether it was unset, empty or set and a digest; a secret-like or overlong value makes the result `not-established` and is neither stored nor shown.
- **Audit validity is separate.** A scope narrows when a check result goes stale, never what an independent review covered: audit and report currency use the whole-repository fingerprint.
- **The reconfirmation token is not independent review.** `confirmed-at:<10 hex>` is the agent's attestation bound to the current fingerprint; it never marks a row Passed, never satisfies an audit, review or approval requirement, and never makes a stale check current.
- **Shared runs record only what ran.** `run --also` writes entries produced by one execution, each bound to its own task, and revalidates every participant under its own lock immediately before recording (approvals as the current approval functions define them, definition, invocation, scope, trust, content and the latest result of the check). No command copies, edits or re-stamps a result. Locks are taken in sorted order within a 30 second total deadline before the run and again within a second 30 second deadline after it; no lock is held while the check runs.
- **Delta reviews are traceable, not self-certifying.** The named audit, its hash, the whole-repository pair and the reviewer are verified against the task's own records.

- **A scope approval is bound to the command.** The approval record stores a digest of the command under both supported argument tokenizers. A changed command or an earlier binding that used POSIX tokens alone requires re-approval. Until then, the check uses whole-repository scope. The digest does not cover the check name, `timeout_s`, `accepts_args`, trust or the resolved program path, so unrelated changes never need a renewal, and command trust stays separate: confirming or revoking trust never changes a scope approval and an approval never grants trust. Removing a declaration that also lists toolchain or env inputs needs the owner's words, because it removes environment checks.

## Recommended order

| Option | Security and privacy | Recovery, offline and cross-agent use | Owner effort |
|---|---|---|---|
| Direct human-source review | Reduces provenance mistakes. Keep private conversation material outside public records; store the smallest necessary evidence. | Works offline when the original source remains accessible. A different agent needs a reliable reference or a new owner check. | The owner confirms at existing gates. The reviewer checks the actual source. |
| F2.3.1 channel metadata and A1 local confirmation | Improves attribution and identifies unverified operators. Minimize identity fields and avoid copying raw local identity by default. | Local CLI remains available offline; share the artifact ID and digest across agents without claiming trust from the local session. Interrupted prompts can be retried without recording approval. | One clear confirmation for the exact artifact, with a full digest and accessible diff. |
| F2.3.2 signed receipts and F2.3.3 gate policy | Can bind a receipt to context if the signer is human-controlled. Key exposure, linkability and replay remain risks to design for. | Offline verification may work across agents once trust roots are distributed. Recovery and key replacement need explicit procedures and cannot silently lower a gate. | More setup and recovery effort; apply proportionately after validating custody and usability. |
| External approval service | May provide stronger provenance with independent authentication, while disclosing project metadata and adding a trust dependency. | Needs service availability and a supported recovery path. Access and verification may vary across agents. | Requires identity and account setup; use only after a separate decision. |

Keep direct review of the owner's actual message for supervised use now. F2.3.1 next adds bounded channel metadata and a clearer local confirmation experience with the operator labelled unverified. Evaluate F2.3.2 receipts only with custody that can separate human authority from agent access, and include artifact context and recovery. Establish F2.3.3 minimum trust rules after deciding how lost credentials, offline work and cross-agent use recover without silent downgrades. Use F2.6.3 for the mature security suite after the existing dependency chain. An external approval service would add availability, privacy and provider dependencies; it is outside this local-first package.

Refresh this document when those controls ship. Date each update and link its exact source and tests. Report unavailable or private evidence as such.

## Event history and recovery (D-048)

The Practical MVP does **not** provide event-log tampering detection or generalized corruption recovery. The expanded event system, the hash-chained event log and guided recovery (F2.1.2, F2.4.1, F2.4.2) are deferred and tracked as TD-31 and R-29 in `docs/roadmap/`. These guarantees stay in force: hash-bound approvals and frozen approved snapshots, approval channel provenance, task and `ACTIVE` locks, state validation, per-file durable writes and revision-bound current evidence. Recovery relies on git history and the migration backups. Updated 2026-12-06.


### Baseline trust boundaries

The configured-command trust check does not authorize programs Git itself may invoke from trusted
repository or local configuration, including filters and external helpers. Review Git configuration
before running Git operations in an untrusted checkout. The low-level Python record writers are
internal primitives. A caller that bypasses the supported CLI and engine API also bypasses their
input and approval guards. D-048 keeps generalized recovery and event history tamper detection deferred.

Windows kept logs require native validation of the account profile, protected directory ancestry,
and both the staged and published file. If an ACL or file identity cannot be established, the
check verdict remains recorded and the optional log is unavailable. A pending log entry means
publication was interrupted and is not evidence of a completed publication.
