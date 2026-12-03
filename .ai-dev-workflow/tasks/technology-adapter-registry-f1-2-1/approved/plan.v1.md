# Implementation Plan: F1.2.1 — Declarative technology adapter registry

> Spec: v1 · a3919a6a
> Frozen once approved. Progress is recorded with `workflow.py step`, never by editing this plan.

## 1. Goal

Deliver a versioned JSON format, published JSON Schema, deterministic loader and bounded read-only evaluator for declarative technology adapters. F1.2.1 does **not** convert existing ecosystem recommendations, activate adapter-supplied checks, or change `init --discover`.

## 2. Current Behavior

`aidw.adapters.detect.detect_checks` constructs root Flutter, Node, Python and other recommendations imperatively, using Git inventory from `project_files`; `aidw.core.setup.discover_project` and `aidw.api.discover_setup` expose them. `tests/test_setup.py` and `tests/golden/init-discover.json` pin recommendations, order and consent. There is no production JSON adapter registry. The installed skill has a Python 3.9 minimum, where `tomllib` is unavailable. F1.1.1 separately proposes a component view; F1.2.2 owns conversion of current ecosystems to adapters.

## 3. Proposed Solution

Add `aidw/adapters/registry.py` (or a comparably narrow module), a version-1 JSON Schema under `aidw/adapters/schema/`, and bundled JSON adapter assets in a dedicated directory. The loader reads only its bundled directory in sorted file-name order, enforces a bounded file size and UTF-8 JSON parsing, validates each document and every condition, then checks duplicate IDs. It constructs an immutable in-memory registry only after **all** entries pass; one invalid entry rejects the whole registry with a safe ID/path reason. No project-local or network adapter source is accepted. A test-only bundled synthetic adapter exercises the loader but is never added to setup suggestions.

Each adapter document has version 1, ID, display name, nonempty `detect` list and optional declarative metadata. Each condition has exactly one operator: `file`, `glob`, `contains`, `json_has` or `toml_has`. JSON Schema documents required fields, types, operator-specific operands and unknown-key policy; runtime validation mirrors those choices. Use closed objects for executable-looking or ambiguous unknown fields and reject unknown operators. The operator language is intentionally small: all conditions must match, with no OR expressions, regex, interpolation, imports, shell, nested executable blocks or network.

The evaluator accepts the shared contract coordinated with F1.1.1: absolute repository root, optional component-relative root (`.` at repository root), and a normalized sorted tuple of eligible repository-relative POSIX file paths. It independently validates root and every supplied path; caller-provided inventory alone is not a trust boundary. Evidence returned to callers is repository-relative. A `file` condition checks exact eligible regular-file presence; `glob` applies a documented bounded case-sensitive path pattern to the supplied inventory, never a filesystem walk; `contains` searches a literal UTF-8 substring in an eligible bounded file; `json_has` walks a documented dotted sequence of object keys only; `toml_has` checks a conservative TOML table/key subset. Every operator refuses symlink paths, including intermediate directories, and outside-root targets. If a platform cannot establish a safe content-read handle, return a bounded evaluation error rather than read outside-root data.

Use a tri-state result: `match`, `nonmatch`, `error`, with safe reason and relative evidence. Missing or excluded files are nonmatches. Malformed JSON/TOML, unreadable/non-UTF-8/oversized input, rejected paths and reached limits are errors. No error can become a confident match. For multiple conditions, evaluate in declared order; return error if any needed condition errors, otherwise nonmatch if a condition does not match, and match only when all match. This precedence prevents a malformed later condition from being hidden by an early nonmatch in the final result; it also keeps diagnostics deterministic and bounded.

For `toml_has`, use the **same strict key-presence parser** on Python 3.9 and 3.13 rather than relying on `tomllib` only on newer Python. Its documented subset covers bare ASCII table/key segments, single-line scalar assignments and simple inline arrays where token boundaries can be validated; it skips comments and quoted value text without inventing keys. Multiline, quoted/dotted key forms or value syntax that the subset cannot safely classify produce `error: unsupported TOML syntax`, not nonmatch or a guessed match. The parser never executes input. Differential tests against `tomllib` on newer Python can be a development oracle for supported examples but cannot be a runtime dependency.

Bound bundle JSON documents and manifest reads, glob candidates and output evidence. Coordinate the exact candidate/read constants with F1.1.1 before concurrent code edits; use the same 4,096-candidate, 256 KiB per-manifest proposal unless an approved implementation plan changes them. Sort all eligible paths and evidence. Diagnostics include a safe relative file name and reason, never manifest values or secret-like text.

The registry remains **disconnected** from `detect_checks`, `discover_project` and `init --discover` for this feature. Exposing metadata through an internal API/test hook is sufficient. No adapter-provided check is run, selected or persisted. The future F1.2.2 conversion may reveal cases not expressible by five operators; do not weaken existing goldens or silently add operators to resolve that later problem.

## 4. Affected Areas

- New schema, bundled-data directory, registry loader/validator/evaluator under `skills/ai-dev-workflow/scripts/aidw/adapters/`.
- A narrowly shared safe-path/read helper only if agreed with F1.1.1 before code edits. No parallel unsynchronized edits to `aidw/adapters/detect.py` or `aidw/core/setup.py`.
- Focused `tests/test_adapter_registry.py` fixtures for schema parity, operators, adversarial inputs, determinism, no execution and Python 3.9 subset behavior.
- Existing `tests/test_setup.py` and applicable goldens are **regression pins**, not expected edit targets. Installer/manifest packaging checks ensure schema and bundled data travel with the skill.
- Task records for check results, fingerprints, audit and documented unsupported syntax.

## 5. Implementation Steps

- **S1:** Pin the current root setup/API/CLI outputs and golden bytes on source `060b54b`; confirm Python, Ruff 0.17.6 and Mypy 1.20.2 baselines. Freeze the shared repository-root, component-root, inventory and evidence contract with F1.1.1. Run official preflight after this plan is approved.
- **S2:** Define version-1 JSON Schema and matching runtime validator (FR-1, FR-2; EC-1, EC-2). Reject missing/unknown/multiple operator fields and invalid path operands before file access. Add valid/invalid fixture pairs and a schema/runtime parity test for every supported keyword used.
- **S3:** Implement sorted all-or-nothing bundled loading and immutable registry results (FR-4; EC-1, EC-8). Test duplicate IDs, unsupported version, invalid JSON, missing asset and repeated loads. Verify the installed skill package includes schema/data when ultimately installed; do not update the current stable installation.
- **S4:** Implement safe inventory normalization and five bounded operators with tri-state results (FR-2, FR-3, FR-5, FR-7; EC-3–EC-7). Use literal `contains`, object-key-only `json_has`, strict Python-3.9 TOML subset and no-follow path policy. Test all positive, negative and malformed cases.
- **S5:** Prove nonactivation and compatibility (FR-6; EC-8, EC-9): exercise an adapter with a poison command string while stubbing process execution, then compare root Flutter/Node/Python `init --discover`/API results and golden bytes to S1. No adapter code or check command executes.
- **S6:** Run the full configured unit, TD-25/security, compatibility and privacy checks on exact final code, plus Ruff/Mypy against pinned baseline, Python 3.9/3.13 and Ubuntu/macOS/Windows CI (AC-1–AC-7). Fix in-scope regressions without changing approved operators or weakening tests.
- **S7:** Independent read-only audit of schema/runtime parity, parser honesty, path/size bounds, deterministic errors, no-execution boundary and setup compatibility. Record code fingerprint, results and unresolved limitations; advance only through official stages. No production commit/push or closure is implied by this plan.

## 6. Important Technical Decisions

- **Data over plugins:** JSON documents and a closed five-operator language are reviewable and safe to parse; executable Python/plugins are later Phase 7 scope.
- **Partial-load policy:** Reject the entire bundle on one invalid document rather than silently using only valid entries; this avoids environment-dependent partial technology knowledge.
- **Error semantics:** Missing evidence means nonmatch. Malformed/unreadable/unsupported evidence means error. Keeping them separate prevents false confidence and clarifies what must be fixed.
- **TOML trade-off:** A strict key-presence subset is less capable than a full parser but supports Python 3.9 without a new mandatory package. Unsupported constructs are explicit errors. Do not treat a parser limitation as absence of a technology.
- **Shared interface:** The first implementation to land should own a single reusable safe-path/read utility; the other feature consumes it after controlled integration. Separate candidate branches can test against the agreed signature without coupling approval of one specification to approval of the other.
- **Complexity (D-045):** No new setup question, mode or developer-facing configuration. Validation happens at adapter-authoring time; runtime users continue to see current root recommendations until F1.2.2.

## 7. Edge Cases

EC-1/2 reject duplicate IDs, invalid versions, unknown/multiple operators and unsafe operands before activation. EC-3/4 handle ignored/outside/symlink/oversized/unreadable paths without external reads. EC-5 checks malformed JSON versus absent/non-object key. EC-6 checks TOML comments/quoted values, supported table keys and explicit unsupported syntax. EC-7 forces a bounded glob error rather than silent truncation. EC-8 verifies metadata is inert and confidence tied to evidence. EC-9 pins current root suggestions. Also test deterministic behavior across repeat loads, path separator differences on Windows, case-sensitive canonical matching and hostile diagnostic strings.

## 8. Testing Plan

For AC-1, validate a corpus of valid/invalid documents against the published schema and runtime decisions for required fields, type, version, operator cardinality and unknown fields; use a small test helper for the schema subset used rather than adding a runtime JSON Schema dependency. For AC-2, run positive, negative and malformed examples of all five operators and all-condition conjunction. For AC-3, use disposable repositories and hostile symlink/ignored/oversized/unreadable fixtures, with a secret marker outside root to assert it never appears in reads or diagnostics. For AC-4, mutate one bundled entry and assert whole-registry refusal, then restore and compare deterministic output. For AC-5, supply an adapter with command metadata and assert no process/config write. For AC-6, byte-compare root proposal/goldens and consent behavior, with no F1.2.2 conversion. For AC-7, run exact final-code unit/security/compatibility, Python/OS CI, pinned Ruff/Mypy, privacy and independent audit. No real project records or installed skill copies are mutated.

## 9. Risks and Dependencies

The approved specification `a3919a6a` is frozen; this plan needs its own owner approval before implementation. DEP-1–DEP-4 and DEP-7 are verified. F1.1.1 is not a formal predecessor, but shared path/evidence semantics and potential helper ownership need coordination before simultaneous code edits. The strict TOML subset may reject real files with unsupported syntax, which must be visible as an error, not misrepresented as a missing adapter. JSON Schema parity is only as strong as the tested subset; an independent reviewer should inspect untested schema constructs. F1.2.2 may need a separately approved format change for full ecosystem parity. Keep TD-25, current setup contracts, published stable v1.0.1 and roadmap untouched.

## 10. Expected Result

A reviewer can validate and inspect a deterministic bundle of safe declarative adapters and see evidence-backed match/nonmatch/error outcomes without executing adapter content or changing setup recommendations. The platform has a tested format foundation for later conversion, not converted ecosystem coverage.
