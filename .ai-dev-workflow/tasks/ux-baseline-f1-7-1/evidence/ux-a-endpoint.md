# UX-A endpoint inventory — disposable fixture

The fixture task `fix-unavailable-item-message` closed as **Completed** at `2026-11-25T12:34:57Z`. The official engine cleared its ACTIVE pointer, and `workflow.py check` found consistent records. The approved spec and plan SHA-256 values are `22f3aaed97f925b2430442c63603097ecf88bc60419ea7cf3c2877218f83dacc` and `241c463d7c2d2d1109b56c6a578c6cfe3e4f18efbb44d82b83c49cd2674e649a`. The final source fingerprint recorded with all checks is `9bf570b37a4ce4ab6666783c6fa92382376c57257dc08a7164797f0fccc8932d`.

`app/favorites.py` differs from the seed by the single spelling correction `availble` → `available`; its endpoint SHA-256 is `83cdb1151cece6d78d155e06b8ea3059cf067ea74ffa0cbe2c022dea3830f702`. Four existing unit tests and four targeted runtime cases passed. The privacy check scanned 38 files with no findings. The independent read-only audit reported GO with no findings. No fixture source or test change was committed or pushed.

The inventory below includes every file in the fixture task directory, including generated scaffolding, the state journal and frozen approval snapshots. Byte counts are raw file sizes. Markdown words are the count of whitespace-separated tokens in `.md` files; `state.json` contributes bytes but no Markdown words. This inventory was taken after closure.

| Task-relative file | Bytes | Markdown words |
|---|---:|---:|
| `approved/plan.v1.md` | 2,319 | 338 |
| `approved/spec.v1.md` | 2,343 | 363 |
| `audit.md` | 2,298 | 308 |
| `dependencies.md` | 127 | 20 |
| `plan.md` | 2,319 | 338 |
| `report.md` | 2,113 | 301 |
| `spec.md` | 2,343 | 363 |
| `state.json` | 11,244 | 0 |
| `verification.md` | 1,829 | 276 |
| **Total: 9 files** | **26,935** | **2,307** |

This is one local small-fix baseline endpoint, not a production delivery or a demonstrated usability improvement. The parent baseline report will reconcile interaction, command, approval, question and elapsed-time measures from the separate private trace and coordinator actions before making aggregate claims.
