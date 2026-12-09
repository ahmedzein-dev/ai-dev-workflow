# Dependencies: F1.1.2 Detection report for missing capabilities

| ID | Type | Class | Gate | Owner | Summary |
|----|------|-------|------|-------|---------|
| DEP-1 | other | Verified | — | Workflow operator | F1.1.1 (detection foundations) is integrated in `phase-1/foundations`; the existing detector, safe manifest reader and tool-presence check are reused |
| DEP-2 | decision | Non-blocking | — | Product owner | Review any change to golden help output before the fixture file changes |

## Details

### DEP-1 — Existing detection

`adapters/detect.py` already detects languages, frameworks, package managers, build and test checks, Makefile test targets, tool presence for recommended checks and single-line GitHub `run:` commands. This task reports the missing categories and does not change the recommended checks.

### DEP-2 — Golden help

A new read-only command changes the workflow help output. The change is presented as an exact diff for owner review before any golden file is edited.
