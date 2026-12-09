# Dependencies: Process runner: F2.5.2

List every external input this task needs: designs, API contracts, data, platform constraints, decisions.
Ask only for what this task actually needs; inspect the code first.

- **Class:** Blocking (required before its gate), Non-blocking (helpful, not essential), Verified (confirmed
  with reliable evidence) or Not applicable.
- **Gate** (Blocking only): the stage it stops — `spec`, `plan`, `implementation` or `completion`.
- **Type:** ui, backend, data, platform, security, third-party, decision, environment or other.

No dependencies identified — every input is in the repository (engine source, the CI matrix that already includes Windows, the approved contract C5). The numeric defaults and behaviors that need an owner decision are stated in the spec's Constraints and are approved with it.

## Details

<!-- One section per dependency, for example:

### DEP-1 — Favorites list response

**Why it matters:** Which requirement depends on it.
**Who provides it:** The person or team who must answer.
**Message to send:**
```text
A ready-to-forward message: the feature context, the exact missing information, specific questions,
and a request for example payloads or responses.
```
**Answer received:** Paste the answer, or "Waiting since <date>".
**Resolution:** What changed in the spec, and the dependency's new Class.
-->
