# Feature Spec: Bundle 1 Questions Engine (F4.1.2, F4.1.3, F4.1.4, F4.4.1, F4.4.2)

---

## 1. Requirements

**Interaction and effort:** User-visible interaction changes by reducing questions: the agent asks fewer, higher-impact questions, shows derived answers for correction, and forwards unknowns to the right owner. No new stage, gate, approval or record family is added. The simplest alternative, a plain unordered list of open questions, was rejected because it cannot tell the agent which question matters now or detect repeats.

**Goal (one sentence):**
Let the agent ask only the few questions that change the next engineering decision, detect contradictions and repeats, and turn unknowns into ready-to-forward messages.

**User story:**
As an engineering owner, I want the workflow to ask only what code and records cannot answer and what matters for the next gate, so that discovery is short and I am not asked the same thing twice.

**Functional requirements:**
- **FR-1:** (F4.1.2, `questions next`) Add a read-only `questions next [--task T]` that lists open `Q` records needed by the task's next approval gate (or by any gate when no task is named). Exclude every question whose key has an answered, derived, assumed or deferred record. Order by impact (high, medium, low), then gate order, then key. Group by needed-by gate and show the reason, impact and gate for each. Writing nothing, it is deterministic for the same records.
- **FR-2:** (F4.1.3, contradictions and re-ask) Add `questions check` that reports (a) two non-open records with the same key whose dispositions differ, and (b) a disposed question whose referenced records changed revision after the disposition. Record the referenced revisions when a question is disposed. A changed reference makes the question eligible to be asked again, with the changed record named as the reason. The check reports and never edits or deletes records.
- **FR-3:** (F4.1.4, budget and repeats) `questions next --task T` limits what it shows by the task's resolved experience: Quick (L0) shows only high-impact questions needed by the next gate; Standard (L1–L2) adds medium impact; Deep (L3) shows all open questions needed by the next gate. A high-impact question needed by the next gate is always shown. Hidden questions are counted and listed on request, never discarded. `questions check` also reports an open question whose key or normalized text repeats a closed one without a changed referenced record (repeated), and an open question whose key already has a derived answer (derivable). `ask` refuses a repeat unless `--because RECORD_ID` names a record that changed since the earlier disposition.
- **FR-4:** (F4.4.1, feature discovery) Add a read-only `questions discover --task T` that proposes questions from the topics of the active profiles (or the bundled generic profile), scaled by depth (L0 none; L1 purpose, impact, behavior, verification; L2–L3 all topics), omitting any topic whose key already exists in the ledger. With `--record` it creates the proposed `Q` records through the existing `ask` path. Add `requirements map --task T`, a read-only report listing each `FR` in the task's spec and the `REQ` records whose source cites it (`spec:<task>#FR-n`), and naming unmapped requirements. It does not block any gate.
- **FR-5:** (F4.4.2, unknown-answer protocol) Add `questions unknown ID --owner OWNER` for a `Q` record. The owner is one of designer, backend, product, qa, devops, security or other. It stores options with their effects and a recommendation on the question and prints a ready-to-forward message with context, the exact missing items, why it matters, the options with effects and the recommendation. Assuming or deferring still uses the existing dispositions. Update the instructions and the generic profile guidance so the agent follows this protocol.

**Out of scope (do NOT build):** Automatic question generation by a model, user-interface screens, new record families, stages or approval gates, enforcement of requirement coverage at approval (F4.3.4), evaluation scenarios (F4.5.1), mentor behavior (F5.5.1), event logs and policy changes to spec and plan gates.

**Affected requirements:** F4.1.2, F4.1.3, F4.1.4, F4.4.1 and F4.4.2 in PHASE_04.md; existing F4.1.1 ledger behavior stays compatible.

**Impact notes:** The question core module `core/questions.py`, `cli/questions.py`, `cli/requirements.py`, `store/engineering.py` (read helpers only), the bundled generic profile guidance, `docs/usage.md` and the golden help output change. Historical `Q` records without the new optional fields read as before.

**Relevant questions:** Not applicable — no blocking question remains open; the mapping from impact to experience is qualitative by design (F4.1.4) and numeric limits are not introduced.

---

## 2. Edge Cases

| ID | Scenario | Expected Behavior |
|----|----------|-------------------|
| EC-1 | The ledger is empty or every question is closed | `next`, `check` and `discover` report nothing to ask and exit successfully without writing. |
| EC-2 | A key has one open and one answered record | The open record is excluded from `next` and reported by `check` as repeated unless a changed reference explains it. |
| EC-3 | A record referenced by an answered question changes | `check` marks the question for re-ask with the changed record; `ask --because` accepts the new question. |
| EC-4 | A task has no resolved depth | `next` uses Standard and says so; `discover` asks for depth to be resolved first. |
| EC-5 | An older `Q` record lacks the new fields | It is read with absent fields as null and is never rewritten by a read command. |
| EC-6 | The profile registry is missing or a selected profile is invalid | `discover` falls back to the generic topics and names the reason. |
| EC-7 | `unknown` is run on a closed question or with an unsupported owner | Refused with an explanation; no record changes. |

---

## 3. Constraints (must NOT change)

- **Protected files / modules:** Historical records, approved snapshots, task history and the installed managing engine.
- **Public contracts:** Existing `questions` actions (`list`, `rebuild`, `ask`, `answer`, `derive`, `assume`, `defer`), F2.7.1 record IDs and revision guards, spec and plan gates, depth and profile contracts.
- **Allowed packages:** Python 3.9 standard library.
- **Architecture:** Reuse `core/questions.py`, `store/engineering.py` guarded writers and `profiles/`. Read commands do not take write locks.
- **Scope:** Only the five features above.
- **If anything is unclear:** Seek owner review if a contract needs a new record family, stage or gate.

---

## 4. Acceptance Criteria

- **AC-1:** Given open, closed and duplicate-key questions at several gates, when `questions next --task T` runs, then only open, non-excluded questions for the next gate appear in a stable order grouped by gate.
- **AC-2:** Given a question answered against a record that later changed, when `questions check` runs, then the question is reported for re-ask with the changed record, and an unexplained repeat is refused by `ask`.
- **AC-3:** Given Quick, Standard and Deep tasks with the same ledger, when `next` runs, then the visible set follows the impact budget, high-impact next-gate questions are always visible and the hidden count is reported.
- **AC-4:** Given a task with an active profile, when `questions discover` runs, then it proposes only unasked topics for the depth, `--record` creates matching `Q` records, and `requirements map` names mapped and unmapped `FR` items.
- **AC-5:** Given an unknown owned by a designer, when `questions unknown` runs, then a complete ready-to-forward message is printed and the question stays open until disposed.

**Done when:**
- [ ] Plan and tests cover selection, ordering, exclusion, contradictions, re-ask, budget, repeats, discovery, mapping and the unknown protocol, with legacy records unchanged
- [ ] Instructions, usage guide and golden help are updated
- [ ] Full suite, privacy scan, Ruff, Mypy and supported-platform CI pass on the exact candidate
