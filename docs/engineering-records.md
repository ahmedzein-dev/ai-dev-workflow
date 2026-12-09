# Engineering record store API

`aidw.store.engineering.EngineeringStore(Path(project))` opens the project-level store.
Use `initialize`, `create`, `read`, `list_records`, and `update` explicitly. Each
read returns a revision. Supply that revision when updating and reload on conflict.
Shared Markdown files use a file-level revision, so an edit to another record in the
same file can also require a reload. Ordinary task commands leave the store alone.

Records use the existing D-021 paths and canonical IDs. Labelled Markdown retains
the human-readable body and typed fields. The question log is engine-written
`questions.jsonl`. Regenerate its Markdown view with `rebuild_question_view()`.
If the view update fails, reload the log before retrying the original operation.
Diagram source and index are separate files. A failure can leave one updated;
inspect both when the engine reports uncertainty. An approval label in a record
does not satisfy an approval gate. Estimates remain uncomputed.

The project lock coordinates engine writers. Updates compare current bytes again
before replacement, which catches manual edits visible before that check. Another
process changing files or directories during an operation can still interfere.
Existing links and Windows reparse points are refused on inspection. POSIX
operations use directory handles and no-follow file opens. Windows directory fsync
is unavailable. The protocol does not provide transactions across files. Mixed
engines and direct writes outside the API remain outside the coordination boundary.

`aidw.store.engineering_migrate.migrate_engineering(Path(project))` previews
available conversion without writing anything. Apply and rollback are explicit.
Backups are kept in the private, Git-excluded lock area. The supported interface
verifies backup and migrated bytes, and refuses rollback over newer edits. If a
migration fails partway, keep the backup and reconcile the reported files. No
production converter or automatic migration is registered.

## Generic approvals and decision sets

Use `workflow.py engineering-approvals review single:baseline:.ai-dev-workflow/engineering/requirements.md`
for one scoped baseline. For a design artifact use `single:design:<path>`, or
`single:decision:<ADR-ID>` for an ADR. Use `set:<id>` with explicit repeatable
`--target decision:<ADR-ID>` arguments for a decision set.

Check the exact snapshots and hashes in the review. Repeat the scope and
members with `approve`, and supply the displayed `--confirm` fingerprint and
the user's actual `--evidence` for A0. The `--interactive` A1 option instead
shows the captured artifacts in a terminal and requests exact confirmation.
A1 reports an unverified operator. Verify actual approval provenance directly.

Use `status` with the scope and, when comparing proposed set membership, the
current list of `--target` values. Use `--history` for the receipt's verified
snapshots. If any set member changes, the receipt stops supplying current
member coverage. Separate single-target receipts keep their own status. If
publication is uncertain, inspect status and history before retrying. Each
scope has one authoritative receipt, with bounded preserved history. The
engine refuses a new receipt version if keeping its history would exceed
the storage bound.

For `decision:` targets the review and the confirmation also check each ADR:
it must be classified consequential, have status proposed, have the required
typed fields and have no open conflict with a `must` requirement. Any
ineligible member refuses the whole scope and no receipt is published. The
review of a decision scope opens with a one-screen `presentation` summary
before the unchanged snapshots. See [decisions.md](decisions.md) for the ADR
fields, lifecycle, delegation policy and conflict rule.

## Objectives, NFR targets and references

`workflow.py objectives create|edit|show|list` records business objectives (`OBJ`): a statement, stakeholders
(`--stakeholder`, repeatable), success metrics (`--success-metric` with a JSON object of `name`, `unit`,
`baseline`, `target`, `expected`, `measured`, `basis` and `measured_source`), MVP and future scope and the failure
impact. A metric with a target or expected value needs a basis, and a measured value needs its source. Lists given
on edit replace the stored list. Facts that were never supplied are shown as not recorded; the engine adds no
defaults.

`requirements create|edit` accepts `--target` (a comparator, number and unit such as `<= 200 ms`) and
`--target-basis` (owner statement, measurement, standard or estimate) on a non-functional requirement. Each view
reports `target_status`: `approved` only while the requirement baseline below is approved and current, otherwise
`proposed` with a reason. The status is derived on every read and never stored, and any change to requirements.md
returns every target to `proposed` until the baseline is approved again.

`requirements create|edit` and `objectives create|edit` take `--ref ID` (the record must exist) and, on edit,
`--unref ID`; an edit without these options keeps the existing references. `workflow.py trace index` lists every
record with its outgoing and incoming references (refs, and for questions supersedes, because and basis) and marks
references to missing records as dangling; `trace refs ID` shows one record. `check` reports dangling IDs, REQ
sources citing a missing `spec:<task>#FR-n` and unreadable record files as errors.

## Requirement baseline

The requirement baseline is `.ai-dev-workflow/engineering/requirements.md`, approved through the existing scope
`single:baseline:.ai-dev-workflow/engineering/requirements.md`. `requirements baseline [--task TASK]` reports its
status, whether a new approval is needed, its size against the approval limits, every target with its status and
the review command; it records nothing.

In feature mode, when requirements.md or a receipt for this scope exists, `approve TASK spec` (A0 and A1) is
refused unless the baseline is approved and current. A current baseline is reused for every task at every depth,
including L0, without a new approval. Present a needed baseline approval with the spec in one owner message. The
spec approval records `baseline_scope`, `baseline_version` and `baseline_manifest_sha256`. The engine re-verifies
the baseline under the engineering lock while it writes the spec approval, after taking the task lock; if the
baseline changed after the readiness check, nothing is recorded and the approval is refused.

Size limitation: every approval stores the full reviewed snapshot in its receipt. The approval review
(`read_review_text`) accepts documents up to 64 KiB (65,536 bytes) and 1,000 lines, and receipt validation
enforces the same byte limit; these are the limits that apply to every reviewed spec, plan and design document.
requirements.md therefore has to stay within that capacity. In a file with several records a requirement takes
about eight lines, so the capacity is roughly 125 requirements, an estimate rather than a fixed record count,
because the byte limit also depends on the length of each requirement. `requirements create|edit` refuses,
before writing, a change that would push the file past the limit, and never refuses a change that does not
enlarge it. `requirements baseline` warns from 80 percent. If the file is already over the limit, the report and
the refusal list the largest records with the exact `requirements edit <ID> --expect-revision <revision>
--statement "<shorter text>"` command. Valid requirements are never discarded to fit, and approval integrity is
not relaxed; raising the capacity needs a change to the receipt format.

The approval review also refuses control and invisible formatting characters (anything not printable except tab
and newline, for example a non-breaking space). `requirements create|edit` refuses text that adds such a
character, and if the file already contains one (for example from a manual edit), `requirements baseline`
reports the scope as unavailable and names each affected record and field with its exact `requirements edit`
command.
