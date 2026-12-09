# Reproducibility check of the replacement UX-B seed (read-only)

Run 2026-12-08 against the preserved fixture `pilot-f171/build/ux-baseline-f1-7-1/ux-b-replacement-1` without changing it.

- Seed commit `2085ffae3ac37a2b9f2d6453a4a9232756caa232` has 28 tracked files.
- All 28 SHA-256 values in `ux-baseline-f1-7-1/evidence/ux-b-replacement-seed-manifest.json` match the blobs in that commit: 28 checked, 0 mismatches.
- The fixture's 18 unit tests pass on Python 3.13.2 (`python3 -m unittest discover -s tests`, OK).
- Not run: Python 3.9 (not installed on this computer); no measurement was repeated.
