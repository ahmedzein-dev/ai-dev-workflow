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

Use `workflow.py engineering-approvals review single:baseline:requirements.md`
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
