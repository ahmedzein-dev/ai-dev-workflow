# Feature Spec: Close the wrapper-prefix false-pass path in check command validation

---

## 1. Requirements

**Interaction and effort assessment.** This is a correctness patch to one function of the verification path, with a small visible change: a check command that starts with a wrapper word (`env`, `nice`, `timeout`, `sudo`, …) is accepted only in a fixed set of fully understood forms; any other wrapper form is refused with the usual explicit-shell remedy. The one-time effort is rewriting such a definition as `sh -c "…"`. Alternatives considered and rejected: keeping the positional guess for option values (the bug: `env -u X sh -c exit 3` is accepted although it records `passed` after running only `exit`), modelling every option of every wrapper (large, platform-specific and still guesswork), and refusing all wrappers (breaks legitimate `env FOO=1 flutter test`). Evidence base: the independent GitHub review of `d7f5a43` and a reproduction run of `command_problem` on the corrected tree.

**Goal (one sentence):**
A wrapper word before a command can no longer hide an explicit shell or a shell builtin from `command_problem`, because only fully understood wrapper forms are accepted and every other form is refused.

**User story:**
As an owner who relies on recorded check results, I want a wrapper prefix never to hide a mis-executed shell command so that a green result still means the configured command really ran.

**Functional requirements:**
- **FR-1:** `command_problem` finds the word a wrapper chain starts by a deterministic grammar, not by guessing which tokens are option values. The supported forms are `env [-i] [-u NAME] [NAME=value]...`, `nice [-n N]`, `timeout DURATION`, and the bare words `nohup`, `time`, `exec`, `sudo`, `xargs`, `caffeinate`, `setsid`, `stdbuf`, `arch`, `doas`, `chroot`, `unbuffer`, `ionice`, `chrt`, `taskset`, `watch`, `flock`, `script` and `command` with no option of their own. Wrappers may nest.
- **FR-2:** A wrapper followed by an option that is not in the supported forms (including `--`, `-S`, `-C`, `-P`, `-a`, `-o0`, `-u` without a value), a wrapper with no following command, or an assignment after a non-`env` wrapper is refused as an unsupported wrapper form, with the existing remedy text and without echoing the command.
- **FR-3:** The word the chain starts is then checked exactly like a first word: an explicit shell gets the unquoted-operator scan and the `-c` script rules (FR-2 and the audit rules of the parent task), and a shell builtin name is refused.
- **FR-4:** Commands that were accepted and remain in the supported forms stay accepted: `env FOO=1 flutter test`, `env -i python3 -V`, `env -u X python3 -V`, `nice -n 5 flutter test`, `timeout 5 flutter test`, `env -u X sh -c 'a && b'`, `nice -n 5 env -u X python3 -V`.
- **FR-5:** Regression tests cover each refused and accepted form, the nested chains, and the reproduction `env -u X sh -c exit 3`. The reproduction is run against the tree before the change to show that it is accepted there.
- **FR-6:** The documentation and the changelog name the supported wrapper forms.

**Out of scope (do NOT build):**
- [ ] Modelling the options of any wrapper beyond FR-1, a shell parser, changing the analyzer, the evidence references or any other behavior of the parent task, changing FlutterOps or the closed parent task's records, publishing v1.0.4, a tag, integration into the development branch, replacing the installed engine, F2.7.2, or changing the Practical MVP scope.

**Depth L3 records.** These fields restate scope that FR-1 to FR-6 and the edge cases already define; they add no requirement.

**Affected requirements:** FR-1 to FR-6 of this spec; FR-1, FR-2 and FR-4 of the closed parent task `check-integrity-td-32-33` (shell syntax, explicit shells and builtins); the existing UXR-6 evidence-generation, freshness and approval protections, which stay unchanged.

**Impact notes:** Configured checks that start with a wrapper in a form outside FR-1 are refused until rewritten with `sh -c`; nothing else changes. State schemas, CLI commands, public names and goldens stay as they are.

**Relevant questions:** Answered by the edge cases: nested wrappers (EC-3), options that consume values (EC-1, EC-2), and wrappers hiding builtins (EC-4). User-interface and network questions are not applicable because the engine is a local command line tool.

**Applicable NFRs:** Security and fail-closed behavior (FR-1, FR-2, FR-3); privacy of messages, which never contain command text (FR-2); compatibility with Python 3.9 to 3.13 on Linux, macOS and Windows with the standard library only; determinism, because the decision depends only on the command text; run time, because validation is one linear scan.

**Failure cases:** Unsupported wrapper options, a wrapper with no command, nested wrappers hiding a shell or builtin, and an explicit shell behind a wrapper with an unquoted script (EC-1 to EC-6).

---

## 2. Edge Cases

| ID | Scenario | Expected Behavior |
|----|----------|-------------------|
| EC-1 | `env -u X sh -c exit 3` or `env -u X -u Y sh -c exit 3` | The `-u NAME` pairs are consumed deterministically, the chain starts at `sh`, and the unquoted `-c` script is refused. |
| EC-2 | `env -S 'sh -c exit' x`, `env -C app cd x`, `env -P /bin sh -c exit 3`, `env -- sh -c exit 3`, `stdbuf -o0 cd app`, `sudo -u root sh run.sh` | Each is refused as an unsupported wrapper option; no word is guessed. |
| EC-3 | `env env sh -c exit 3`, `nice -n 5 env -u X cd app`, `timeout 5 sh -c exit 3` | The chain is followed through every wrapper to its final word, which is then refused as an unquoted script or a builtin. |
| EC-4 | `sudo cd x`, `xargs cd`, `time cd x`, `env FOO=1 cd x` | The builtin name behind the wrapper is refused. |
| EC-5 | `env`, `nice -n 5`, `timeout 5` with nothing after the wrapper | Refused: a wrapper is not followed by a command. |
| EC-6 | `env -u X sh -c 'a && b'`, `nice -n 5 env -u X python3 -V`, `timeout 5 flutter test`, `env bash -c "echo $HOME"` | Accepted; they run exactly as written. |

---

## 3. Constraints (must NOT change)

- **Protected files / modules:** the UXR-6 evidence, approval and freshness code; the analyzer code; the closed task `check-integrity-td-32-33` and its records.
- **Public contracts:** public function names and signatures (`tests/golden/workflow-public-names.txt` and the signature pin), CLI output, state schemas.
- **Allowed packages:** the Python standard library only.
- **Architecture:** the change stays inside `core/command.py`; the import-cycle rule holds.
- **Scope:** only `core/command.py`, its tests, the changelog and the two documentation sentences that name wrapper forms.
- **If anything is unclear:** stop and ask. Do not guess.

---

## 4. Acceptance Criteria

- **AC-1:** Given `env -u X sh -c exit 3` and the other forms of EC-1, when `command_problem` runs, then each is refused, and the same input is shown accepted on the tree before the change.
- **AC-2:** Given the unsupported options of EC-2, when `command_problem` runs, then each is refused as an unsupported wrapper form without echoing the command.
- **AC-3:** Given the nested chains of EC-3 and the builtins of EC-4 and the missing command of EC-5, when `command_problem` runs, then each is refused.
- **AC-4:** Given the accepted forms of EC-6 and FR-4, when `command_problem` runs, then each is accepted.
- **AC-5:** Given the full suite, goldens, pins, ruff, mypy, version consistency and the privacy scan, when they run on the corrected tree, then they pass with the public names unchanged.
- **AC-6:** Given the exact corrected candidate commit, when the CI matrix runs (ubuntu, macOS and Windows on Python 3.9 and 3.13, plus lint), then every job passes.
- **AC-7:** Given the correction, when an independent reviewer examines only the changed `core/command.py` code and its tests, then there is no open Critical or Important finding.

**Done when:**
- [ ] All requirements implemented
- [ ] All edge cases handled as specified
- [ ] Required tests pass: `test_check_integrity`, the existing suites and goldens, and the `unit` and `privacy` checks
- [ ] ruff and mypy report no new findings
- [ ] CI passes on the exact corrected candidate commit
- [ ] An independent review of the affected correction has no open Critical or Important finding
- [ ] The changelog and the documentation name the supported wrapper forms
