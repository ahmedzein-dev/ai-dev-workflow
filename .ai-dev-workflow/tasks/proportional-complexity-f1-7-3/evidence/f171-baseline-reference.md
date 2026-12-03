# F1.7.1 baseline reference for F1.7.3 DEP-3

**Review date:** 2026-12-01 UTC. **Purpose:** durable, bounded evidence for the existing completion dependency, not integration approval or a product-improvement claim.

The official F1.7.1 task `ux-baseline-f1-7-1` closed locally as **Partially Completed** at `2026-12-01T17:32:22Z`. Its approved specification SHA-256 is `ba853683d5641201e88329b5a9c00bf622b82ca79679a0b221f11d43c4dd85ea`; revised approved plan SHA-256 is `cd06f4bbeb356bd70cda1bcc4fe27d037ac7ff23e22faa6238a7cf5439ae517b`. The owner accepted the bounded valid UX-A and prospectively authorized replacement UX-B baseline and its disclosed measurement, fixture, runtime, observation and read-isolation limits. The independent final audit found GO for that bounded evidence and local closure. The original unauthorized UX-B remains preserved and excluded; F-4 is Critical/Accepted as historical, and TD-19 remains unresolved.

The attached `f171-baseline-final.zip` is a byte-verified copy of all 30 parent task-record files, SHA-256 `599cc361ee056be508c186d7eb3ba2059b9598183f753bc2b2105e68caf61d61`. Its key files have these hashes:

| Parent task file | SHA-256 |
|---|---|
| `state.json` | `107158dcf3e2e9211fef0d31acdce751eb6c111b2cea08260c4ba05e0f1590e9` |
| `report.md` | `fc9e72b9c760c37812bb821152180f2d4dc2dd412e352b2079f0262272a58a9a` |
| `audit.md` | `ff0bbc4c6a2586e8e7048e06f982fce5b9fca68cbbdd32bc6cd17d98a0583ac3` |
| `verification.md` | `1f5538e0ca0b7751ebad7cdb3339072d30ddcfa707ab2ad8cc2357a768fd7b9b` |
| `evidence/ux-b-replacement-seed-manifest.json` | `97da01e14888fab9a3f6a38ec5b74737b7d60da381519f9399f84ee1dd2da1c4` |

FR-1's managing development source was `060b54b6769509350a801bd9aa8434362b600c00`; the installed stable skill matched v1.0.1 commit `6a7cba0da146421e51988edf386fbfb3adda5f20`. The pinned **pre-change** template SHA-256 was `574d3677a6a4f773352e6ffadf959e794bd9c985e25dea0556c53f37b5296ffc`; configuration `8db1ad1e590f000a160fc9e6803c6141fb3e31466f08a6c2266faa0002ebe396`; rules `21a06d6f89d9bd27e16585563609f944cb7086ab1ab12ee610552f88f369fd40`. The F1.7.3 candidate's separate template SHA-256 is `fb24138f2a8cbe58b98c185ce4c30d9f227a6d6c4668ee7bc66b83fc0ac5c4b3`. The baseline runs used their own pinned clone; candidate edits stayed isolated and did not replace those inputs. This is verified isolation of the **inputs**, not proof that shared-host read permissions prevented every possible agent read. No observed contamination was found.

The parent official unit check passed 243/243 at source fingerprint `1eead6dee6`; final parent privacy scan was 255 files with zero findings. UX-A's fixture checks and genuine approvals remain recorded. Replacement UX-B had genuine specification and plan approvals before preflight/edits, 18/18 fixture tests, privacy 37/0 and an independent candidate audit GO. Its first useful result has an estimated bound; full interaction, command and question totals are unavailable for documented coverage reasons. No speed or superiority claim is inferred.

**Dependency interpretation:** The approved F1.7.3 specification, plan and DEP-3 require a baseline captured, preserved and independently verified before integration, rollout or closure. They do **not** require F1.7.1 to have the formal outcome `Completed`. The accepted bounded baseline meets the stated data dependency despite the parent's honest `Partially Completed` outcome. The integration owner must still verify this reference and current candidate source, and obtain separate authorization for any production merge or rollout. The installed engine has no integration gate; this evidence alone authorizes no integration.
