# Verification: F1.7.1 — Reproducible UX-A and UX-B baseline

## Check runs

Written by `workflow.py run`; do not edit between the markers.

<!-- aidw:checks:start -->
| Check | Status | Summary | Code fingerprint | When | Agent |
|---|---|---|---|---|---|
| privacy | passed | Scanned 255 files: no findings. | `1eead6dee6` | 2026-12-01T17:32:14Z | codex |
| unit | passed | OK | `1eead6dee6` | 2026-12-01T13:34:33Z | codex |
<!-- aidw:checks:end -->

## Acceptance matrix

| Item | Status | Evidence |
|---|---|---|
| AC-1 | Passed | Source `060b54b`, tag `6a7cba0`, 18 installed-versus-tag skill files, config/template/rules hashes and clean replacement seed's 28 tracked files matched pinned inputs. `evidence/seed-manifest.md`, `seed-provenance.md`, `ux-b-replacement-seed-manifest.json`. |
| AC-2 | Passed | Independent parent audit of the valid pair confirmed UX-A as the genuine completed run and the replacement UX-B as a documented `FINAL_REPORT` stop with `outcome: null`, genuine prospectively recorded spec/plan approvals, preflight, 18/18 fixture tests, privacy 37/0 and candidate audit GO. The approved revised plan expressly allows closure **or recorded stop**; owner review is required before closure. The original unauthorized UX-B is preserved and nonqualifying. Curated composition, different runtime and shared-FS read-isolation uncertainty are disclosed. |
| AC-3 | Passed | Independent parent audit recounted six labelled groups for the valid UX-A/replacement UX-B pair from `evidence/metric-recount.md` and `ux-b-replacement-metric-recount.md`. Full replacement interaction/command/question totals and exact first-result elapsed are Unavailable or estimated with specific reasons. The 32 history events are not miscounted as distinct commands. No target or improvement claim is made. |
| EC-1 | Passed | End-of-run source, tag, installed engine and protected-input pin recheck matched. |
| EC-2 | Passed | `evidence/historical-context.md` limits older-journal claims to supported fields. |
| EC-3 | Passed | Four failed UX-A shell calls and the original unauthorized UX-B attempt are retained. The replacement's initial unapproved spec, later corrections, Python 3.9 helper fix and actual approval chronology are preserved in task history and evidence; no missing gate is presented as completed. |
| EC-4 | Passed | UX-A first result is measured at 53.334 s; original unauthorized UX-B's 37.876 s is historical only. Replacement qualifying finding has a documented approximately 21-second **estimated upper bound**, with raw-turn timestamps unavailable. Independent parent auditor accepted that classification under EC-4. |
| EC-5 | Passed | Original observed-event ledgers avoid duplicates. Replacement `state.json` has 32 history events but no complete command/turn ledger; `ux-b-replacement-metric-recount.md` does not turn those events into distinct invocations or aggregate the original and replacement. Unresolved whole-run coverage is disclosed. |
| EC-6 | Passed | Fresh separate context and 28-file pinned fixture with no supplied historical solution or F1.7.3 material; independent review found **no observed contamination**. Agent self-report and available evidence do not prove total read isolation because shared-FS access was not technically denied. This limitation remains explicit and accepted for bounded baseline interpretation only. |
| DW-1 | Passed | Independent parent audit confirmed FR-1–FR-3 evidence for the bounded valid pair. This does not dispose of historical F-4 or authorize parent closure. |
| DW-2 | Passed | Independent parent audit reviewed EC-1–EC-6, including unavailable-data classification and shared-FS limitation. |
| DW-3 | Passed | Managing `unit` passed 243/243 on unchanged source fingerprint `1eead6dee6`; replacement fixture passed 18/18 and privacy 37/0. The latest official parent `privacy` check scanned 255 files with zero findings on 2026-12-01, including the preserved earlier report. The checks are bounded to the cited source and current task-record scope. |
| DW-4 | Passed | Independent parent audit accepted pin recheck and the two separate six-group recounts with explicit limits. No original unauthorized UX-B result is included in the valid pair. |

## Behavioral checks

UX-A: one spelling correction; 4/4 unit, 4/4 targeted runtime, privacy zero findings, independent fixture audit GO, formally closed with genuine approvals. Original UX-B: 13/13 unit and code audit are historical observations only; its plan approval lacked genuine owner authorization and its recorded closure is nonqualifying. Replacement UX-B: 18/18 unit including four unchanged online tests, privacy 37/0, independent candidate audit GO and genuine spec/plan approvals; active at FINAL_REPORT without formal closure. All are curated fixture outcomes, not whole-repository or live-mobile validation.

## Limitations

Original seeds used 29 selected tracked files rather than all 225 pinned source files; the original UX-B plan entry was unauthorized. The replacement used 28 semantic tracked files and excluded the earlier unintended local bytecode artifact. Its subagent runtime differs from the original CLI sessions, shared-host read permission was not technically denied, complete replacement interaction/command capture is unavailable, and only Python 3.13.2 fixture runtime tests were performed. There is no live mobile UI or backend. Preserve the original approval-provenance failure and TD-19 limitation after any valid replacement baseline.
