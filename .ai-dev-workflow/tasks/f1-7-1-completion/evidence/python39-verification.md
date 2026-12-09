# Python 3.9 verification of the 28-file replacement fixture (LOCAL, not GitHub CI)

Owner decision D1 option B (2026-12-09): one temporary Python 3.9 from a trusted source, used once, then deleted.

## Source, version, size (reported before running tests)

- Source: conda-forge channel (`https://conda.anaconda.org/conda-forge`, osx-arm64), via the local conda 24.3.0 with `--override-channels`.
- Exact version: Python 3.9.23 (`python-3.9.23-h7139b31_0_cpython`).
- Download size: 21.1 MB in total for 16 packages (the interpreter package 10.5 MB, SHA-256 `f0ef9e79987c524b25cb5245770890b568db568ae66edc7fd65ec60bccf3e3df`; the other 15 are its dependencies including openssl 3.0 MB, tk 3.2 MB, pip 1.1 MB). Size was taken from `conda create --dry-run` before installing. No separate checksum list was independently verified beyond conda's own package integrity checks.
- Isolation: environment prefix and package cache under the session scratchpad only; no sudo, no PATH or shell configuration change. One first attempt tried to write `~/.conda/environments.txt` and was blocked and rolled back; it was repeated offline with `HOME` pointed at a scratchpad directory so nothing outside the scratchpad was written.

## What ran

- A copy of the preserved working tree `pilot-f171/build/ux-baseline-f1-7-1/ux-b-replacement-1` (HEAD `2085ffae3ac37a2b9f2d6453a4a9232756caa232`, plus its two modified files `app/favorites.py` SHA-256 `1bdb9a9c…` and `tests/test_fixture_favorites.py` SHA-256 `c240dbdf…`). The original was not modified.
- Manifest check against the seed commit: 28 files checked, 0 mismatches; the seed commit lists exactly 28 files.
- `python3.9 -m unittest discover -s tests` (Python 3.9.23, bytecode writing disabled): **Ran 18 tests, OK**.
- Comparison run on Python 3.13.2 in the same copy: Ran 18 tests, OK (same as the earlier 2026-12-08 result).

## Limits

No log of the Python 3.9 run was kept: the interpreter was deleted afterwards and the console output was not saved. The 18/18 result on 3.9.23 rests on this record, made at the time of the run, and could be reproduced only by repeating the run.


This is a local run on one macOS arm64 machine with a conda-forge build. It is not the GitHub CI matrix (ubuntu/macos/windows) and says nothing about other operating systems. The fixture is a synthetic Python fixture; no live backend, UI or device. The temporary interpreter is deleted after use (see the task report for the final state).

## Cleanup
After the run the temporary environment, package cache, scratch HOME and fixture copy were deleted from the scratchpad; nothing persists on the machine. The preserved fixture was not modified (its git status is unchanged: the same two modified files as before).
