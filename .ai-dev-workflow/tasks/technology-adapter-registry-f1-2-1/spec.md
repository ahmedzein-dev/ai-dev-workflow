# Feature Spec: F1.2.1 — Declarative technology adapter registry

---

## 1. Requirements

**Goal (one sentence):**
Let engineers define and inspect safe, versioned JSON technology adapters that the workflow can validate and evaluate as data, without changing current project setup suggestions or executing adapter content.

**User story:**
As an engineer, I want a reviewable adapter format and loader so that technology knowledge can be added and verified without writing executable detection code.

**Functional requirements:**
- **FR-1:** Publish a versioned JSON adapter format and JSON Schema for one adapter document. A document has schema version 1, a stable nonempty adapter ID and display name, a nonempty `detect` list, and optional declarative technology, framework, package-manager, evidence/confidence and check-proposal metadata. The schema and runtime validator must agree on required fields, types, unsupported versions and unknown condition operators. Adapters are data, not Python modules.
- **FR-2:** Define each `detect` entry as one condition using exactly one of the five approved operators. `file` tests exact eligible relative-file presence; `glob` tests an eligible relative path against a documented bounded pattern; `contains` tests a literal UTF-8 substring in an eligible file; `json_has` tests presence of a documented nested object-key path in an eligible JSON file; `toml_has` tests presence of a documented table/key path in an eligible TOML file. All entries in the `detect` list must match. No expression evaluation, executable regex, shell interpolation, arbitrary imports or network access is permitted.
- **FR-3:** Evaluate conditions only within a supplied repository or component root and its eligible relative-file inventory. Normalize paths, reject absolute paths and traversal, and never follow or count symlink paths as matches, even if their target is inside the root. Respect Git ignore eligibility inherited from the supplied inventory; a future component-discovery caller may pass a component-relative subset. Bound glob enumeration and file reads, and report a limit reached rather than silently claiming full coverage. Evaluating an adapter is read-only and cannot run or configure a proposed check command.
- **FR-4:** Provide a deterministic, standard-library-only loader and registry for bundled JSON adapters. Validate every entry before making the registry available; reject a duplicate adapter ID, unsupported version or invalid document with a safe, actionable diagnostic rather than silently overriding or partly activating the registry. Repeated loads of the same unchanged input produce the same order and results.
- **FR-5:** Return a result that distinguishes match, nonmatch and evaluation error. Missing eligible evidence is a nonmatch; malformed or unreadable input and reached resource bounds are errors, never matches. Matched results carry repository-relative evidence paths. A declared confidence label must be tied to that evidence and must not imply certainty beyond it. Diagnostics give a bounded reason without quoting manifest contents or secret-like values. `json_has` walks dotted object keys only, not array indices; `toml_has` walks a documented, tested table/key subset. Unsupported path or TOML syntax produces an explicit error rather than a guessed match.
- **FR-6:** Keep the current `init --discover`, `detect_checks`, CLI/API output, root-level single-technology recommendations, check IDs, commands, order and user confirmation behavior unchanged during F1.2.1. A bundled synthetic adapter may be validated and evaluated through the new registry for tests, but must not add or replace setup recommendations until F1.2.2 is separately approved.
- **FR-7:** Support Python 3.9 and 3.13 on Ubuntu, macOS and Windows with no new mandatory runtime package. For `toml_has`, use a documented, tested key-presence subset compatible with Python 3.9; unsupported TOML constructs produce an explicit nonmatch/error, not an unsafe guess. Any JSON Schema file is a reviewable format contract; runtime validation cannot require installing a third-party schema package.

**Out of scope (do NOT build):**
- [ ] Convert the 11 existing ecosystems to adapters (F1.2.2), add new ecosystems (F1.2.3), or change the current setup recommendations.
- [ ] Load project-local adapters or decide their trust/precedence policy (F1.2.5); execute Python plugins, adapter-supplied commands, or network-fetched code.
- [ ] Implement nested component discovery (F1.1.1), component-scoped check IDs (F1.1.3), manifest-diff readers (F1.2.4), output parsers (E1.3), or schema-2 project configuration and `cwd` (F1.4.1).

---

## 2. Edge Cases

| ID | Scenario | Expected Behavior |
|----|----------|-------------------|
| EC-1 | Two bundled adapters share an ID, or one uses an unsupported schema version | The whole registry load is refused with a safe ID/path diagnostic; no first-wins or partially active registry. |
| EC-2 | A condition has an unknown operator, multiple operators, missing operand, invalid glob, absolute path or `..` segment | Schema/runtime validation rejects it before file access or evaluation. |
| EC-3 | A candidate file is absent or outside the eligible inventory; another is unreadable or oversized | Absence/ineligibility is a nonmatch. Unreadable/oversized input is an error with a safe reason. None is a match. |
| EC-4 | A symlink inside the root points to a file inside or outside it | No operator follows or counts the symlink as a match; outside-root content is never read. |
| EC-5 | `json_has` sees malformed JSON, a non-object path segment, or a missing key | Malformed JSON is an error; a non-object segment or absent key is a nonmatch. No key is invented and content is never executed. |
| EC-6 | `toml_has` sees a supported table/key, comments or quoted values, then an unsupported or malformed path | A key in the documented subset matches; comments and value text do not create false keys; unsupported or malformed syntax is an error. |
| EC-7 | A bounded glob matches several eligible files or reaches its limit | Matching/evidence order is stable. Reaching the limit is an error, never reported as complete coverage. |
| EC-8 | A valid bundled adapter declares a check command or confidence label | Loading and evaluation expose only validated metadata and evidence; they do not run the command, alter setup choices or claim proven confidence. |
| EC-9 | Current root Flutter, Node or Python project runs `init --discover` after the registry is added | Existing suggestions, IDs, commands, order, consent and pinned output remain unchanged. |

---

## 3. Constraints (must NOT change)

- **Protected files / modules:** Do not modify completed task records, published v1.0.1, user-installed copies, unrelated roadmap files, or existing project data. Preserve TD-25 validation and state protections.
- **Public contracts:** Keep `workflow.py` CLI and `aidw` API setup output stable. Existing `detect_checks` and `discover_project` results remain unchanged for the same inputs until a separately approved conversion. Do not silently enable an adapter or configured check.
- **Allowed packages:** Python standard library only in the installed skill; no new mandatory dependency. Keep compatibility with Python 3.9 and 3.13.
- **Architecture:** Extend the existing `aidw/adapters/` package with data-only format, schema, loader, validation and evaluator boundaries. Keep the setup-facing detector in `aidw/adapters/detect.py` and `aidw/core/setup.py` behaviorally unchanged. A component root and eligible-file inventory are explicit inputs so this work can later compose with F1.1.1; no dependency on an unapproved component implementation is introduced. The target architecture's Node adapter is illustrative, not a frozen schema.
- **Scope:** Only F1.2.1 adapter format, schema, conditions, bundled registry/loader and tests; no broad refactor or premature conversion. Coordinate shared root/evidence interfaces with F1.1.1 before concurrent implementation.
- **If anything is unclear:** stop and ask. Do not guess.

---

## 4. Acceptance Criteria

- **AC-1:** Given valid version-1 and invalid adapter documents, when the published JSON Schema and runtime validator inspect them, then required-field, type, version and condition-operator decisions agree and invalid documents are refused before registry activation.
- **AC-2:** Given synthetic eligible files and an adapter using each of `file`, `glob`, `contains`, `json_has` and `toml_has`, when conditions are evaluated, then each operator has documented positive, negative and malformed-input results and a multi-condition adapter matches only when every condition matches.
- **AC-3:** Given ignored, outside-root, symlink-escape, oversized, unreadable and over-limit files, when an adapter is evaluated, then it reads no ineligible or outside file, executes no content, reports the relevant limit or failure safely, and never turns it into a confident match.
- **AC-4:** Given duplicate IDs, unsupported versions or malformed bundled entries, when the registry loads, then it rejects the entire registry with deterministic safe diagnostics; given unchanged valid entries, repeated loads return the same order and results.
- **AC-5:** Given a valid synthetic adapter with a proposed command and confidence metadata, when it is loaded and evaluated, then its metadata and repository-relative evidence can be inspected without executing the command, modifying project configuration or claiming unsupported certainty.
- **AC-6:** Given representative root Flutter, Node and Python repositories, when `init --discover` and the API run on final F1.2.1 code, then existing recommendations, IDs, commands, order, consent behavior and applicable golden outputs remain compatible with the pre-feature baseline.
- **AC-7:** Given the exact final code, when the relevant unit/security/compatibility suite, Python 3.9/3.13 and Ubuntu/macOS/Windows CI, Ruff, Mypy and pre-publish privacy checks run, then no F1.2.1 regression or new diagnostic is introduced; pre-existing findings, if any, are reported rather than relabeled as passing. An independent audit checks the no-execution boundary and evidence integrity.

**Done when:**
- [ ] FR-1–FR-7 and EC-1–EC-9 have tests or explicit evidence against the final code.
- [ ] Root detection compatibility, consent and applicable historical goldens are verified; F1.2.2 and F1.2.5 remain separate.
- [ ] Required unit, security, Python 3.9/3.13, three-OS CI, Ruff, Mypy and privacy checks are run and reported with exact results.
- [ ] Independent audit reviews schema/runtime parity, path bounds, no-execution, compatibility, known limitations and record integrity.
