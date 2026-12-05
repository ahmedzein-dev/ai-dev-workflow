# UXR-6 release safety specification

## Goal

Keep the original implementation visible and require current evidence after approved artifacts or verification inputs change.

## Required behavior

1. Preserve the first valid implementation baseline across plan renewals. A renewal may create a separate session checkpoint. Scope, attribution and audit retain visibility into the full task from its original baseline. Preserve existing snapshots, notes and historical results.
2. Bind implementation progress and acceptance evidence to the active approved spec and plan digests. When either digest changes, record prior progress and matrix as history and require fresh completion and verification records for the new pair. The active matrix must start without inherited results. Retained IDs, old notes and successful old checks do not establish current completion. Identical approved content may reuse current evidence only when its other inputs match. Use the existing approvals, stage progression and preflight.
3. Bind a check result to its effective configured definition, actual invocation, current approved pair, repository source and relevant verification inputs. Include check command, arguments, parser and failure policy, plus effective workflow config, template and rules when they affect verification. Validate declared project-local inputs through existing safe path handling. Treat older results without the required identity as stale for active gates. If inputs change while a check runs, record no fresh success. Unknown external inputs do not establish reuse.
4. TESTING, AUDIT, outcome and closure must consume the same current-evidence rules. Refuse to advance or lower the allowed outcome when current evidence is missing, mismatched or unresolved. A failed or incomplete history or matrix write must never make prior evidence current. Preserve evidence and refuse advancement when revision records disagree.

## Compatibility

Use additive schema-1 fields with validation. Historical closed tasks and approvals stay readable and unchanged. Active legacy tasks must re-record unbound progress and verification before advancing. Reuse a legacy original baseline only when existing history establishes it was not replaced. If the original scope cannot be established after a historical renewal, report it as uncertain and require a supported recovery before claiming completion. Do not guess a baseline or require blanket migration. Preserve stable normal commands and apply existing check, approval and lock rules.

## Acceptance and regression coverage

- A disposable revision with the same S1, AC-1 and check ID retains its original scope. The old results cannot advance TESTING or AUDIT, authorize Completed, or close as Completed. Valid current results permit the normal path.
- Changing the command, arguments, parser, failure policy, recorded verification input or tracked verification script invalidates the affected result. Inputs that change during execution cannot yield a fresh success. A repeat approval of identical bytes, commit of identical code and unrelated history writes preserve demonstrably fresh checks.
- Existing valid approvals remain immutable. Old closed tasks still load. Active unbound and historically rebased tasks fail closed. Simulated interrupted revision writes preserve prior records and refuse advancement. Run the existing lifecycle, API, CLI golden and state store tests, audit the final diff and verify release CI and affected installation paths.

Out of scope: partial approvals, item-level semantic reuse across revisions, a separate revision engine, automatic reconstruction of missing history, and cross-file transaction guarantees. Focused diffs and affected-item review are future usability improvements under the existing roadmap.
