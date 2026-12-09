# Representativeness and supersession

## What the baselines represent
- UX-A: a controlled small fix (one-word correction) with genuine spec and plan approvals, on a curated fixture.
- Replacement UX-B: a controlled standard feature with approvals (offline favorites sync, 18 tests), on a 28-file curated Python fixture from pinned source `060b54b` and stable v1.0.1.
- Both used the same stable engine v1.0.1 and the same model. The replacement kept the original UX-B prompt and first-result rule from approved parent plan v2; UX-A ran under its own approved plan. Each is one bounded observation of the workflow at small-fix and standard-feature size.

## What they do not represent
- The full 225-file development repository or any real project; a live backend; a mobile UI or device; Python 3.9 on CI or other operating systems (see `python39-verification.md` for the one local 3.9 run).
- Other agent runtimes: UX-A used Codex CLI `0.171.0-alpha.13`; the replacement UX-B used a separate subagent runtime, so the pair is not strictly like for like.
- Read isolation: the replacement's no-prior-solution claim is self-reported; shared filesystem permissions did not block reads. This is an uncertainty, not evidence of leakage.
- Interaction, command and question totals are unavailable for the reasons in `ac10-mapping.md`; elapsed intervals include owner waits and are not effort.
- Fixture size: the owner accepted the 28-file size as non-blocking (DEP-2) because reproducibility (28 of 28 hashes, 18 tests passing) and the AC-10 mapping are demonstrated here. This does not make the fixture a full-repository sample.

## Supersession
The original 29-file seeds carried an unintended bytecode artifact (F-1, owner-Accepted), and the original UX-B plan approval came from an unsent draft (F-4, owner-Accepted historical Critical). For baseline use, the valid pair is UX-A plus the prospectively approved 28-file replacement UX-B; the original attempts remain preserved history and are not combined with it. This neither authorizes the original execution nor resolves TD-19.

## No claim
No usability target, improvement, productivity, competitive or decision-quality claim is made or implied. The values are baseline observations only.
