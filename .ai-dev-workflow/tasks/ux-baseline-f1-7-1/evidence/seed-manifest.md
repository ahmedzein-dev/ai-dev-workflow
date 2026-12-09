# Fresh-run fixture seeds — setup evidence

This record describes test-only local repositories. Their commits are not feature commits or release evidence. The fixture directories are ignored by the managing checkout and contain no historical AIDevWorkflow task records, approval snapshots, ACTIVE pointer, roadmap scenarios, or completed saved-favorites task.

| Input | Pinned identity |
|---|---|
| Managing source | `060b54b6769509350a801bd9aa8434362b600c00` |
| Installed managing engine | AIDevWorkflow `1.0.1`, verified against tag commit `6a7cba0da146421e51988edf386fbfb3adda5f20` |
| Fixture skill files | The 18 files under `skills/ai-dev-workflow/` from the verified `v1.0.1` tag, replacing the development skill files in the first local setup commit |
| Project configuration SHA-256 | `8db1ad1e590f000a160fc9e6803c6141fb3e31466f08a6c2266faa0002ebe396` |
| Spec template SHA-256 | `574d3677a6a4f773352e6ffadf959e794bd9c985e25dea0556c53f37b5296ffc` |
| Template rules SHA-256 | `21a06d6f89d9bd27e16585563609f944cb7086ab1ab12ee610552f88f369fd40` |

The fixtures copy the pinned source's favorites module and tests into `app/favorites.py` and `tests/test_fixture_favorites.py`, with the pinned project configuration, templates and privacy tool. Only the listed source files and the stable release skill are included; this keeps historical solutions and later roadmap scenario descriptions out of the fresh agent workspace. `README.md` identifies each synthetic fixture. The UX-A seed changes only the unavailable-item message to `availble`; its existing assertion still expects `available`. UX-B leaves the starting app and tests unchanged and adds a short behavioral brief without prescribing synchronization decisions. Each final seed has 29 tracked files and a clean working tree.

`seed-provenance.md` records the exact starting app/test hashes, observed source-to-seed delta and a **post-run reconstructed** relative-path copy recipe. The original bootstrap shell transcript is unavailable; the recipe must not be described as its verbatim executed commands.

| Scenario | Final local seed commit | Pre-run unit result | Pre-run privacy result |
|---|---|---|---|
| UX-A | `031c36efa572d4f03d564a24e0fd51af0b336e15` | 4 tests; 1 expected failure from the seeded typo | No findings |
| UX-B | `dc73d318e0dea7d79db79f1d3ede99fc9efffe0c` | 4 tests passed | No findings |

The fixture `git` histories contain setup commits only; later source edits and task records were left uncommitted. Both fresh tasks subsequently ran and closed; their endpoints are recorded in `ux-a-endpoint.md` and `ux-b-endpoint.md`. The Codex workspace-write policy does not prevent reading every other path on the machine; the fresh-session instructions and separate workspace limit what is supplied to each agent, and the completed command traces show no cross-workspace read. This is a read-access limitation, not proof of total isolation. Setup and observer effort are outside the normal workflow user-effort counts. The curated tree and an unintended local-only bytecode file are disclosed in `fixture-composition-review.md`.
