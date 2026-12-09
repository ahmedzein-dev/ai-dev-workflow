# UX-B replacement seed: controlled preparation

This records preparation **before** the fresh replacement-agent invocation. Attempt ID: `ux-b-replacement-1`; proposed fixture task ID: `ux-b-offline-favorites-replacement-1`. This is a local, disposable 28-file fixture, not a full-repository or production measurement. The original unauthorized UX-B attempt and valid UX-A run remain untouched.

## Pinned inputs and relative-path operations

- Development source: `060b54b6769509350a801bd9aa8434362b600c00`; stable v1.0.1 tag target: `6a7cba0da146421e51988edf386fbfb3adda5f20`.
- Copied these seven paths as pinned development Git blobs to the same relative paths: `.gitignore`, `.ai-dev-workflow/.gitignore`, `.ai-dev-workflow/PROJECT.md`, `.ai-dev-workflow/config.json`, `.ai-dev-workflow/templates/spec-kit.md`, `.ai-dev-workflow/templates/spec-kit.rules.json`, `tools/prepublish_check.py`.
- Copied `examples/sample-task/project/app/favorites.py` to `app/favorites.py`, and `examples/sample-task/project/tests/test_favorites.py` to `tests/test_fixture_favorites.py`, without altering their bytes.
- Copied the 18 tracked `skills/ai-dev-workflow/` files from the verified v1.0.1 tag to the same relative paths. They match the installed stable copy byte-for-byte.
- Added the same one-line synthetic UX-B `README.md` as the first fixture. Did not add previous task records, ACTIVE, approval snapshots, implementation, historical solutions, or expected findings. Did not recreate the unintended Python bytecode file from the earlier 29-file fixtures.
- Initialized the disposable local Git repository and made one test-only seed commit, `2085ffae3ac37a2b9f2d6453a4a9232756caa232`, on fixture `main`; there is no remote. The seed has 28 tracked files and a clean worktree. The relative-path content and SHA-256 of every file are recorded in `ux-b-replacement-seed-manifest.json`. This is a content/provenance record, not a verbatim shell-command transcript.

Key content hashes: configuration `8db1ad1e590f000a160fc9e6803c6141fb3e31466f08a6c2266faa0002ebe396`; template `574d3677a6a4f773352e6ffadf959e794bd9c985e25dea0556c53f37b5296ffc`; rules `21a06d6f89d9bd27e16585563609f944cb7086ab1ab12ee610552f88f369fd40`; app `83cdb1151cece6d78d155e06b8ea3059cf067ea74ffa0cbe2c022dea3830f702`; test `59b0fd2cc216f56e60864ad86dcd6a6d4bccf4633c6110ae21a03ca53decbfd0`.

## Starting checks and measurement boundary

- `python3 -m unittest discover -s tests`: 4/4 passed before agent work.
- `python3 tools/prepublish_check.py`: 28 files scanned, no findings before agent work.
- Before invocation, Codex CLI `0.171.0-alpha.13.2` with a workspace-write sandbox was considered; the actual fresh run used a separate Codex subagent context (`fork_turns=none`, model `gpt-6.2-sol`) with the fixture working root and instructions not to read outside it or call the network. It did **not** run under that CLI's workspace-write sandbox. This runtime difference from the original Codex CLI `0.171.0-alpha.13` runs, and the lack of OS-enforced read isolation, are comparability limits.
- Original UX-B prompt and qualifying-first-result rule remain the exact text in approved plan v2. The agent must stop at the specification and plan approval gates; neither is yet approved. Setup wall time and exact shell-command count were not captured and must not be invented. Future measurement will label them unavailable if not reconstructed from reliable evidence.

The curated fixture omits unrelated repository content, live backend and UI. The previous 29-file seed included an unintended compiled bytecode file; this replacement deliberately excludes it. Comparisons with UX-A must disclose both limits.
