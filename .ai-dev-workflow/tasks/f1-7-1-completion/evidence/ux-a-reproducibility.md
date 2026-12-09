# UX-A fixture reproducibility check (S3b, read-only, 2026-12-09)

Method: `git show 031c36efa572d4f03d564a24e0fd51af0b336e15:<path> | shasum -a 256` against the preserved UX-A fixture repository (`pilot-f171/build/ux-baseline-f1-7-1/ux-a`), compared with the hashes recorded in `ux-baseline-f1-7-1/evidence/seed-manifest.md` and `seed-provenance.md`. Nothing in the fixture was modified; no test or measurement was run or repeated.

| Portable file | Recorded SHA-256 (source) | Computed from seed commit | Result |
|---|---|---|---|
| `app/favorites.py` (UX-A, typo seed) | `e51cc9d6…19e0` (provenance) | `e51cc9d6…19e0` | Match |
| `tests/test_fixture_favorites.py` | `59b0fd2c…bfd0` (provenance) | `59b0fd2c…bfd0` | Match |
| `README.md` | `37b62caf…9f146` (provenance) | `37b62caf…9f146` | Match |
| `.ai-dev-workflow/config.json` | `8db1ad1e…e396` (manifest) | `8db1ad1e…e396` | Match |
| `.ai-dev-workflow/templates/spec-kit.md` | `574d3677…ffc` (manifest) | `574d3677…ffc` | Match |
| `.ai-dev-workflow/templates/spec-kit.rules.json` | `21a06d6f…d40` (manifest) | `21a06d6f…d40` | Match |

6 of 6 recorded hashes match; 0 mismatches. The seed commit tracks 29 files, matching the recorded count. The other portable files are recorded only as "byte-for-byte equal to the pinned source or tag" (no per-file hash for them), so they were not individually hash-recorded. Independent reviewer cross-check (S7): the other 26 UX-A seed blobs equal the replacement manifest hashes (same pinned source and tag); the 2 differing paths, `README.md` and `app/favorites.py`, are the intended per-scenario differences. No drift found.

Current working tree: `app/favorites.py` is modified (the task fix; its hash `83cdb115…f702` equals the pinned source, consistent with the fix restoring the original word). That is the recorded end state, not seed drift.

## Limitation F-1 (unchanged, disclosed)
The seed commit also tracks one unintended file, `skills/ai-dev-workflow/scripts/__pycache__/workflow.cpython-313.pyc` (the only `.pyc` among the 29 files). Its compiled filename contains a private machine path, it cannot be rebuilt byte for byte from a portable recipe, and it was not the managing engine used by agents. UX-A reproducibility is therefore claimed for the portable files above, not for that artifact or for byte-identical seed commit IDs.
