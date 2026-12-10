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
| S-04 | A pulled or cloned repository contains altered check commands. Running a check can invoke an unintended program. | Review of configured and discovered checks reduces risk. The development engine uses project configuration in `aidw/api.py::run_check`. No separately trusted local confirmation of configuration hashes is claimed. See `aidw/store/config.py::load_config` and `aidw/api.py::run_check`. |
| S-05 | A repository or caller controls command arguments or the selected executable. Unsafe execution can alter data or spread secrets. | The normal check runner invokes subprocesses with argv and does not request a shell. Command text that needs a shell (operators, expansion, builtins, environment prefixes) is refused, and a Windows `.bat`/`.cmd` first word is refused when an argument contains cmd.exe metacharacters. Explicit shells, executable contents and PATH resolution still require trust, and the engine does not judge whether a command proves what its name suggests. A parsed analyzer result must agree with the exit code. See `aidw/core/command.py`, `aidw/core/checks.py`. |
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
| Receipt replay across task, repository or version | Current hash and snapshot mismatch checks cover changed artifacts within a task; F2.3.2 adds verifiable context binding and replay refusal. See tests/test_approval_receipts.py. F2.6.3 owns the broader security suite. |
| Edited artifact/state, stale check, interrupted persistence | Existing API, scenario and state store tests cover hash revalidation, freshness, schema and per-file failures. Coordinated tampering and multi-file atomicity are outside current evidence. |
| Secret-like agent/session/check ID | TD-25 regression cases cover early refusal and active hook fail-closed behavior for recognized patterns and invalid session structure; pattern-scanner limits apply. |
| Unconfirmed check command | Current tests exercise execution and check evidence. Refusal based on a trusted configuration hash is a future design and requires separate verification. |
| Outside manifest or malformed path | Existing development discovery and adapter tests cover candidate/path validation and linked files. Other surfaces require their own tests. |
| Interrupted or unavailable trusted channel | Future tests should verify that no result is silently upgraded, existing approvals remain readable and a user can retry intentionally without holding a task lock during human input. Current human-source evidence may be unavailable. |

## Running external programs (F2.5.2, contract C5)

The engine starts check commands and receipt signing tools through one runner, `aidw/infra/process.py` `run_process`. It never uses a shell. The program runs in its own process group (a job object on Windows, created suspended and resumed only after it is inside the job, so it can start no child outside it). On timeout the whole group or job is stopped; after a normal exit any leftover member is terminated. If containment or cleanup cannot be established or confirmed, the result carries an error and the engine records the check `blocked`, never passed. Output goes to anonymous owner-only temporary files, never pipes, so a program cannot block on a full pipe; at most `max_output_bytes` (default 32 MiB) of it is retained and a SHA-256 covers all of it (measured on macOS with Python 3.13 with `tracemalloc`: peak Python memory is about 2 times the cap for ASCII output and up to about 8 times the cap in the worst case, for example 4-byte characters or invalid bytes, because the retained bytes are read, decoded and joined; at the 32 MiB default that is up to about 256 MiB, against the whole output held before). Reading the finished output files for the digest takes time proportional to what the program wrote and is not counted in the timeout. **That cap bounds memory and retained output, not temporary disk use**, which equals what the program writes (bounded by its timeout and the free space). The temporary files can hold secret-bearing output while the program runs; the runner never writes them into a record or log, they are closed on every path, and no secure erasure is claimed. A truncated result is never a pass for a check that has an output parser. A deliberately detached process (a new session or its own job) is outside the cleanup guarantee, and on a host whose init process does not reap orphans cleanup may be reported as unconfirmed (fail closed). The runner reads no keys or passphrases and confers no authority: key custody for signed approvals stays in the F2.3.2 decision.

## Signed approval receipts (F2.3.2)

The detached receipt binds the repository scope, task, approval kind, snapshot version and full SHA-256,
outstanding challenge, evidence digest, authorized signer and prerequisite bindings. The verifier checks
the stored artifact and current trust at approval gates. Receipt validity is separate from check-result
freshness. A closed record with a revoked key fails current signed verification, while the stored
signature remains historical evidence.

- **A2** uses an enrolled dedicated Ed25519 key encrypted with a passphrase. Keep the key and its
  protected askpass program on a separate trusted system or in an isolated owner account beyond
  agent reach. Unlock it per signature. SSH agent forwarding, caching and unattended use defeat
  the custody model. A2 reports authorized software-key signing under that process. The signature
  itself contains no user-presence bit.
- **A3** uses an enrolled Ed25519 security key and its signed user-presence bit. Keep the device
  and credential handle under owner control and require a touch on every use. Device provenance is
  established at enrollment. The SSH signature alone does not attest hardware origin or identify
  the person touching the device. The cross-platform synthetic A3 fixture uses software-generated
  signatures to test verification. A physical signing exercise requires separate device evidence.

### Provision the protected registry

The owner or delegated system administrator provisions an UTF-8 JSON manifest. Its fields are
`schema` (integer 1), `namespace` (`aidw-approval-receipt-v1`), `checkouts` (canonical absolute
checkout paths mapped to stable repository scope identifiers), `signers` and `revoked_fingerprints`
(a list, empty at initial enrollment). Each signer has `repo_scope`, `principal`, `public_key`
(OpenSSH type and base64 blob, without comment), `fingerprint` (the OpenSSH SHA256 fingerprint),
and `custody` (`owner-passphrase` or `owner-hardware`). Use aliases and dedicated receipt keys.
The owner signer maintains the same protected public enrollment without needing a candidate checkout
mapping on that machine.

- **Linux** reads `/etc/aidw/approval-trust.json`. **macOS** reads
  `/private/etc/aidw/approval-trust.json`. Provision root ownership, directories readable and
  traversable by the verifier, and a readable manifest with no group/other writes. Do not link
  any component of the trust path. On macOS the trust path must have no extended allow ACEs.
- **Windows** reads `Manifest` as `REG_BINARY` at `HKLM\SOFTWARE\AIDevWorkflow\ApprovalTrust`
  in the fixed 64-bit view. Use a local administrator to write the UTF-8 bytes. Own the key and
  parent with Administrators or System and grant ordinary verifier accounts read and
  READ_CONTROL only. SYSTEM, Administrators and Windows TrustedInstaller are the permitted
  privileged owners. The loader checks owners and DACLs on each opened key and rejects untrusted
  modification rights, unknown ACL form, registry links, missing descriptors and unreadable data.
  CREATOR OWNER and OWNER RIGHTS are evaluated only after owner validation. Inherited grants
  with concrete trustees remain subject to the same checks.
- **OpenSSH** verification uses the protected system `ssh-keygen`. Missing tooling or unsafe
  trust refuses signed operations. The candidate's PATH, environment trust variables, repository
  config and checkout files cannot select the signing trust root. On Windows the engine checks owners, DACLs
  and reparse status on the executable, owner signing paths, and verifier scratch paths. Unprovable
  protection is a refusal. Win32 OpenSSH gets its startup ProgramData value from that protected scratch directory.

### CI and recovery

The protected CI workflow selects the approved verifier revision, repository scope, exact candidate
Git object, task and required document set. Provision the public manifest from protected CI
configuration at the machine location above and run the reviewed verifier from outside the data-only
candidate checkout. Start it with controlled Git and process configuration and no private keys,
candidate code execution, network access, or checkout credentials. Use
`check <task> --repo <candidate-checkout> --require-signed spec --require-signed plan`
when both receipts are required. Ordinary `check` still verifies signed records it finds and
continues to read A0/A1 records. Complete replacement of local history with unsigned records remains
outside default-A0 verification. The protected caller's required targets expose missing or lowered
approval channels for that candidate.

For rotation, enroll the replacement while the previous key remains authorized if overlap is
appropriate. On exposure, loss or change of custody, add the old fingerprint to
`revoked_fingerprints`, remove its active enrollment and synchronize the manifest to local and CI
verifiers. Review and sign affected revisions again. Do not backdate or accept an earlier
verification as a substitute for current trust. If no key qualifies, obtain new enrollment before
using the signed gate.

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
