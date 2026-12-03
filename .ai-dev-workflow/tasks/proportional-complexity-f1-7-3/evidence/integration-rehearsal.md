# F1.7.3 — isolated integrated-source rehearsal

**Scope:** local rehearsal only. No commit, push, production merge, rollout, installed-engine update or task closure. The F1.7.3 candidate remains in its isolated clone at AUDIT.

## Exact source

The latest fetched `origin/phase-1/foundations` and local development branch both resolve to `060b54b6769509350a801bd9aa8434362b600c00` (ahead/behind `0/0`). A separate clone `integration-f173-rehearsal` was created from that commit. The candidate patch SHA-256 is `714d43822a49de660396188247e5adf500b54c32b08729ea9fc998eb1acca001`; `git apply --check` succeeded before application. The patch changes only `.ai-dev-workflow/templates/spec-kit.md` (+7 prose lines) and `docs/usage.md` (+22 lines). No task records or private backups were copied into the source rehearsal.

The rehearsal file hashes exactly match the independently audited isolated candidate:

| File | SHA-256 |
|---|---|
| `.ai-dev-workflow/templates/spec-kit.md` | `fb24138f2a8cbe58b98c185ce4c30d9f227a6d6c4668ee7bc66b83fc0ac5c4b3` |
| `docs/usage.md` | `bc2ea84df3657abfdb87e277fe8be61d89a70395f3d8c7cef734b0e9deb45113` |

The engine's `code_fingerprint` is identical in the candidate and rehearsal: `6fb88dfdc45a9edac8f4c20f93a13a52c2acee422317360902290303f510e5de`. The independent candidate audit GO therefore reviewed the **same source bytes**; this byte identity does not itself audit the later integration process or authorize rollout.

## Local verification on the rehearsal

| Check | Result |
|---|---|
| Python 3.13.2 full unit suite, `python3 -m unittest -v` from `tests` | **243/243 passed**, 177.925 seconds |
| Privacy, `python3 tools/prepublish_check.py` | **225 files, zero findings**, repeated after tests |
| Ruff 0.17.6, `ruff check .` | Passed, no diagnostics |
| Mypy 1.20.2, `mypy` | Passed, no issues in 33 source files |
| `git diff --check` | Passed |
| Candidate/rehearsal source fingerprint and two file hashes | Exact match |

The full suite includes the existing security, compatibility and golden tests; no test was edited or removed for this rehearsal. The pinned development commit has an earlier successful seven-job GitHub run, but **no GitHub CI run exists for this uncommitted rehearsal**. Windows, Ubuntu and Python 3.9 were not executed on this exact rehearsal. A later authorized integration commit needs its own exact-commit CI and independent integration-diff review. The separate F1.7.1 baseline data dependency is now documented as Verified in the F1.7.3 task records, while production integration remains separately held.
