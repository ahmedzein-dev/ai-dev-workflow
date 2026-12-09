# Decision records (ADRs)

A consequential engineering decision is recorded as an ADR in `.ai-dev-workflow/engineering/decisions/`, one file
per decision, and approved through the existing hash-bound engineering approvals. `workflow.py decisions` writes
the typed fields; every write is revision-guarded, so reload and retry when the engine reports a changed revision.

## Fields

Create a draft with `decisions create --file adr.json` (or `--file -` for standard input) and simple text fields
as flags (`--title`, `--problem`, `--slug`, `--tradeoffs`, `--impact`, `--reversibility`, `--consequences`,
`--only-one-reason`, `--reconsider-when`). Edit with `decisions edit ADR-ID --revision REVISION`.

| Field | Content |
|---|---|
| `title`, `problem`, `slug` | Required on create. The slug names the file and cannot change. |
| `requirements` | Existing REQ, CON or ASM IDs; they become the record's links. |
| `alternatives` | Two or more entries with `name`, `advantages`, `disadvantages`, `cost`, `complexity`, `risk`; with one realistic option, record `only_one_reason`. |
| `criteria` | `name` and an optional `weight`. A weight needs `weight_approval`, the owner's own words. No score or ranking is computed. |
| `tradeoffs`, `impact`, `reversibility`, `consequences`, `reconsider_when` | Text. |
| `recommendation` | `{"choice": ..., "reasons": [project-specific reasons]}`. |
| `claims` | `text` and `type`: fact, assumption, estimate, recommendation or unknown. Facts, estimates and assumptions need a `source`. `recommendation_depends: true` marks a claim the recommendation depends on. |
| `numbers` | `value`, `unit`, `source` and `assumptions`, all required. |
| `conflicts` | Recorded conflicts with requirements (see below). |

Unknown fields, empty text, a missing linked record, a weight without approval and a number or fact without a
source are refused, and nothing is written. Refusals name the field, never its value. Values that look like
credentials are refused by the engine's secret check, and control or invisible formatting characters (other than
line breaks and tabs) are refused so that no summary can hide the snapshots that follow it. ADRs written before this format stay readable: `show` and
`list` report their missing fields as unresolved and flag unknown fields.

`status`, `class` and `class_reason` are changed only by `decisions status`, `classify` and `delegate`.
`status_reason`, `status_evidence`, `superseded_by`, `listed_at_gate`, `basis`, `reevaluations` and a conflict's
`recorded_revision` are written only by the engine; supplying `basis` or `reevaluations` to `create` or `edit` is
refused as engine-owned and nothing is stored.

`decisions show ADR-ID` summarises the ADR, lists its open unknown, estimate and assumption claims and, when the
recommendation depends on an estimate or unknown, advises "consider a spike or proof of concept". The advice never
blocks approval and creates no record. `--details` prints the full alternatives, criteria, claims and numbers.

## Lifecycle

`decisions status ADR-ID STATUS --revision REVISION` moves an ADR by this table:

```text
draft -> proposed | under-discussion | rejected | deferred
proposed <-> under-discussion ; proposed | under-discussion -> rejected | deferred
deferred -> proposed ; needs-re-evaluation -> proposed ; rejected: terminal
any status except draft and rejected -> needs-re-evaluation | superseded
```

Rejected and deferred need the owner's own words as `--evidence` and a `--reason`; needs-re-evaluation needs a
`--reason`; superseded needs `--superseded-by ADR-ID` naming another existing ADR. Supersede chains are not built.

`approved` is never written to an ADR. `list`, `show` and `present` display "approved" only while the latest
receipt of some approval scope lists the ADR at its current revision. After an edit the display becomes "changed
since approval"; the stored status and all receipt history stay, and a fresh approval of the new bytes is needed.

## Decision basis and re-evaluation

When `create` or `edit` sets `requirements`, the engine records a `basis`: for every named REQ, CON and ASM record,
the SHA-256 of that record's canonical JSON (ID, family, schema, refs, fields and body). Editing one requirement
leaves the digest of every other record in the same file unchanged, so only a change to a record the decision names
matters. A newly named record gets its current digest, a record no longer named is dropped, and the other entries
are kept as recorded.

An ADR whose stored status is not rejected or superseded reads `needs re-evaluation` in `list`, `show` and `present`
while its basis lacks a named record, differs from that record's current digest, or names a record that is missing
or whose file cannot be read. The view names the changed records (changed, missing or unreadable) and the exact
command, and says when the approval receipt still matches the ADR bytes: the receipt and `engineering-approvals
status` are unchanged, only the basis changed. This is computed on every read and never stored. An ADR whose stored
status is needs-re-evaluation reads the same way. Such an ADR is not eligible for approval.

`decisions reevaluate ADR-ID --expect-revision REVISION --reason TEXT` records the current digest of every named
record and appends `{at, reason, changed}` to the engine-owned `reevaluations` list. It is refused, and nothing is
written, when the basis is already current ("basis is current; nothing to re-evaluate"), when the revision is stale
(reload and retry), or when a named record is missing or unreadable (repair it or remove it from `requirements`).
Re-evaluation changes the ADR's bytes, so the decision must be approved again; a delegated decision is listed for
veto again. ADRs written before the basis existed have none: if they name records, they read needs re-evaluation
until `decisions reevaluate` records it.

## Citing decisions in plans

A plan cites a decision by writing its canonical ID anywhere in plan.md. The canonical ID is `ADR-` and the record
number with at least four digits, exactly as the store names it. Each distinct ID counts once.

| Text in plan.md | Meaning |
|---|---|
| `ADR-0007`, `decision:ADR-0007`, `see ADR-0007-cache.md` | Cites ADR-0007. |
| `ADR-12345` | Cites ADR-12345 (numbers above 9999 have no leading zeros). |
| `ADR-7`, `ADR-00007`, `adr-0007`, `ADR 7`, `ADR_0007`, `ADR0007` | Refused by `plan-check`: not canonical; write `ADR-0007`. |
| `_ADR-0007_`, `*ADR-0007*` | Cites ADR-0007 (only an ASCII letter or digit right before `ADR` hides it). |
| `ADR‑0007` (Unicode hyphen or dash), `ADR` + no-break space + `0007`, `ADR-٠٠٠٧` (non-ASCII digits) | Refused by `plan-check`: not canonical; write `ADR-0007` with ASCII characters. |
| `ADR-0007` with a zero-width space, word joiner, soft hyphen or byte order mark inside, full-width `ＡＤＲ-0007`, `ADR` + thin, ideographic or tab space + `0007` | Refused by `plan-check`: it reads as an ADR ID only after invisible characters are removed and Unicode compatibility forms are folded (NFKC); write `ADR-0007` in plain ASCII. It is never cited. |
| `ADR records`, `the ADR folder` | Not a citation (no number). |

The rule is conservative by design: nothing that looks like an ADR ID escapes the gate. Citations are counted only from the text as written; a normalized copy (invisible characters removed, NFKC) is scanned only to find tokens hidden from the plain scan. Look-alike letters from other scripts, such as Greek alpha, and an ID split across lines are not detected. `plan-check` (and so entry
to PLAN_APPROVAL) refuses a non-canonical token, a cited ADR without a record and more than 64 distinct cited ADRs.
Its JSON lists each cited ID once under `decisions` with its status and reason; a cited ADR that exists but is not
yet approved is advisory there, so the owner can approve the decisions and the plan in one message.

`approve TASK plan` and the interactive approval refuse the plan, recording nothing, unless every cited ADR is
valid:

- a consequential ADR is valid while a verified receipt lists it at its current revision and its basis is current;
- a delegated ADR is valid only when its delegation record names no D-023 test and states why none applies, no
  conflict is open, its stored status is not rejected, deferred, superseded or needs-re-evaluation, it was listed at
  a gate, the delegation policy is approved and current, and its basis is current. Delegation never replaces a
  required owner approval, and an ADR edited after delegation is invalid until it is delegated or approved again.

Each refusal names the ADR, one reason (not approved, changed since approval, needs re-evaluation, status,
delegated decision not listed at a gate, delegation policy not current, receipt could not be verified, record
missing or unreadable) and the next command. Present the decision set with the plan: the owner approves the
decisions (`engineering-approvals approve set:ID ...`) before or in the same message as the plan. A successful plan
approval records an additive `decisions` list (ID, revision, class and, for a consequential ADR, the receipt scope
and version) and its message names the bound ADRs. A cited ADR that changes between interactive review and
confirmation refuses the confirmation with "Approval context changed". The binding is taken from exactly the bytes frozen as the
snapshot; an approved plan whose binding names other ADRs than its snapshot cites is not valid.

## When a decision or requirement changes later

For an active task, the approved plan is not valid while a bound ADR has another revision, is no longer valid or
cannot be read; the approved spec is not valid while a REQ mapped to the task (its `source` cites
`spec:TASK#FR-n`) differs from the requirements.md snapshot of the bound baseline receipt version, was added or
removed since then, or the bound version cannot be verified. `status`, `check`, `preflight`, `step`, the stage gates
and the edit hook stop with the reason and the renewal path: re-evaluate and approve the decision again (or approve
the baseline again), move the task back with `stage TASK PLAN_APPROVAL --reason TEXT` (or SPEC_APPROVAL), and renew
the approval with the owner's words. A plan approved before this rule whose snapshot contains an ADR ID needs one
renewed approval. Closed tasks are never re-evaluated. `staleness` lists all of this read-only; `amendment TASK
plan` previews what a renewal changes.

A REQ is mapped to a task when its `source` contains any `spec:TASK#FR-n` citation, even if other text surrounds it.
`staleness --task TASK` limits the approvals section to that task; the section listing decisions that need
re-evaluation stays global, because a decision is not owned by one task.

## Classification and delegation

`decisions classify ADR-ID --revision REVISION --class consequential --test TEST` records which D-023 tests apply:
`hard-to-reverse`, `crosses-components`, `affects-data`, `security`, `cost`, `public-contract`,
`conflicts-with-requirement`, `profile-marked`. A decision that names a test, or has an open conflict, cannot be
delegated; an ADR recorded with a test must first be reclassified without it (with a reason) before it can be
delegated.

Delegation follows a written policy. `decisions policy init` writes `.ai-dev-workflow/engineering/delegation-policy.md`
from a template that restates the D-023 tests and the delegated examples; it never overwrites an existing policy.
The owner edits it and approves it through the existing scope
`single:baseline:.ai-dev-workflow/engineering/delegation-policy.md`. `decisions delegate ADR-ID --revision REVISION
--reason TEXT` records a delegated decision only while that approval is current: a missing, unapproved or edited
policy is refused. The next `decisions present` lists each delegated decision once for the owner to veto and
records that listing (only the decisions it displays; the rest are listed by the following presentations, and a
new delegation is listed again); `engineering-approvals review` shows the same list without recording it. A veto is
`decisions status ADR-ID rejected --evidence "<owner's words>" --reason TEXT`. Delegated decisions are never
approved as members of a decision set.

Task entries recorded with `workflow.py decision TASK --text --evidence` are unchanged. `decisions list` shows
them as "recorded (delegated), legacy format", read-only.

## Conflict rule

Add a conflict by editing `conflicts` with a new entry `{"requirement": "REQ-n", "description": ...}`. The REQ
must exist; the engine sets `status` to open and `recorded_revision` to that requirement's content revision (its
refs, fields and body, independent of other requirements in the same file). Recorded conflicts cannot be removed
or reopened. To resolve one, change its `status` to resolved with:

- `resolution_kind: requirement-changed`, accepted only when the requirement's content has changed since the
  conflict was recorded; or
- `resolution_kind: decision-changed`, with the owner's words in `resolution`.

An open conflict with a REQ whose `priority` is `must` (trimmed, case-insensitive) blocks approval. A conflict that
names a missing or unreadable REQ blocks approval and cannot be resolved. An open conflict with any other priority
is shown in the presentation and does not block. The engine blocks only recorded conflicts: detecting a conflict
is the agent's job.

## Approval flow

`engineering-approvals review set:ID --target decision:ADR-1 --target decision:ADR-2 ...` (up to 16 members) or
`single:decision:ADR-ID` first checks every member. A member is eligible only when it is classified
consequential, its stored status is proposed, title, problem, alternatives (or only_one_reason), tradeoffs,
impact, reversibility, recommendation and consequences are present, every typed field is valid, no weight lacks
approval and no conflict blocks it. Any ineligible member refuses the whole scope with each member's problems, and
no receipt is published. The same check runs again inside the publication lock when the approval is confirmed.

The review output starts with a `presentation` field: a summary of at most 40 lines of at most 100 characters
giving, per decision, the recommendation, why, risks and limits, what approving means (the ADR's exact SHA-256 is
bound, edits void it, it approves no code or plan) and what happens next (resolved conflicts are listed with how
they were resolved), followed by delegated decisions
awaiting veto. The full hashed snapshots, the manifest and the confirmation fingerprint follow unchanged; the
interactive A1 review prints the summary before the unchanged snapshots and unverified-operator notice.
`decisions present SCOPE [--target ...]` prints the same summary.

One owner message approves the whole set; each ADR keeps its own revision and SHA-256 in one receipt. ADRs
approved before this check keep their receipts and status display, but cannot be approved again until they are
eligible.

## Counting approvals

`decisions interactions` reports, per decision scope and in total, the confirmed approvals in the receipt history
and the number of ADRs they covered, labelled "measured from receipts". Stale receipts are counted and labelled
not current; receipts that cannot be verified are reported as unavailable. Reviews, refusals and chat turns are
not recorded and are reported as unavailable. This is a local counter, not comparable with the F1.7.1 baseline,
and it claims no improvement.

## Limits

- No automatic conflict detection, scoring or ranking of alternatives, spike records, supersede chains or
  reconsider-when triggers. ADR citations are read from plan.md only, not from spec.md or other documents.
- One receipt file that cannot be verified, unless its scope is known and names other targets, makes every
  consequential decision it could cover invalid until it is repaired (fail closed); `staleness` names it.
- Receipts and records are local files; the engine does not detect tampering with their history.
- The delegation-policy check is made by the `decisions` command, which reads the policy's receipt status; the
  Python function `core.decisions.classify` trusts the policy state its caller passes.
- The summary width is counted in characters; wide scripts can render wider than 100 terminal columns.
