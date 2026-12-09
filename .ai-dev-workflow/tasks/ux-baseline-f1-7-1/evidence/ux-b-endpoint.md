# UX-B endpoint inventory — disposable fixture

**Post-review authorization correction:** The engine recorded the plan approval and closure shown below, but the owner has clarified that the plan approval text came from an unsent review draft. The snapshot hash and check results are real records; they do not establish valid pre-implementation authorization. See `ux-b-approval-integrity.md`. The original UX-B fixture records remain unchanged.

The fixture task `offline-favorites` closed as **Completed** after a separate read-only audit. The official engine cleared its ACTIVE pointer and found consistent records. The approved spec and plan SHA-256 values are `9393621174ff92f6ee1207562a8a273cb0a1ea39b2fd8d78e71fa8089d3d76f5` and `cedcd93ed65ca183e92ac3d4a074822ab2828c72b514a14dda91a00c07b84b56`. The final source fingerprint recorded with all checks is `c0fba52dce0654feba6970fe554db8ae2b0013f4d9a4d941c5336e482fce1ad4`.

Only `app/favorites.py` and `tests/test_fixture_favorites.py` differ from the seed. Their endpoint SHA-256 values are `4e72386fbad5239bfc2553f660427963fbe32daba1ffbcb4b8ffaae7da6f347f` and `560d3354f7f6ed8d31b40c0eabbf31102c19cb51dd7988f365aff0752b505d74`. The independent reviewer verified the two-file diff SHA-256 `642b501f075106881d5b0f2b013af1086b6dece3a7b3fef7fd9c9e303426a08a` and reported GO without open implementation findings. The official unit check passed 13 tests, including four existing online regressions; the privacy check scanned 38 files with no findings. No fixture source or test change was committed or pushed.

The inventory below includes every file in the fixture task directory, including generated scaffolding, `state.json` and frozen approval snapshots. Byte counts are raw file sizes. Markdown words are whitespace-separated tokens in `.md` files; `state.json` contributes bytes but no Markdown words. This inventory was taken after closure.

| Task-relative file | Bytes | Markdown words |
|---|---:|---:|
| `approved/plan.v1.md` | 7,260 | 1,048 |
| `approved/spec.v1.md` | 5,260 | 778 |
| `audit.md` | 3,241 | 400 |
| `dependencies.md` | 1,550 | 234 |
| `plan.md` | 7,260 | 1,048 |
| `report.md` | 2,949 | 376 |
| `spec.md` | 5,260 | 778 |
| `state.json` | 13,677 | 0 |
| `verification.md` | 4,281 | 558 |
| **Total: 9 files** | **50,738** | **5,220** |

The model assumes one shopper, serial reconnect and a simulated remote that retains outcomes by operation ID. It does not represent a production mobile UI, live backend or cross-device conflict handling. The curated fixture composition and local-only bytecode artifact are disclosed separately in `fixture-composition-review.md`. The parent baseline report will reconcile all interaction and command measures from the private trace and controlled-integrator actions before aggregate claims.
