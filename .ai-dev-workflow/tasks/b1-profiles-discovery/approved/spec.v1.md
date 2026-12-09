# Feature Spec: Bundle 1 Profiles and Discovery Content (F3.1.3, F3.2.2, F4.2.2, F5.5.1)

---

## 1. Requirements

**Interaction and effort:** User-visible interaction changes by adding profile content: for UI work the agent now reviews designs, applies design topics and reports unverified visual results; for other work nothing new is asked. No new stage, gate, approval, setting or record family is added. The simplest alternative, one long generic guidance file, was rejected because it cannot distinguish backend, mobile and frontend work or record why a topic does not apply.

**Goal (one sentence):**
Give the agent profile-specific topics, discovery interviews, design-review rules and engineering-partner behavior, with a recorded reason whenever a topic does not apply.

**User story:**
As an engineering owner, I want the agent to apply the right backend, mobile or frontend topics, review existing designs, challenge risky choices and say honestly what is not verified, so that work is coherent and I decide with evidence.

**Functional requirements:**
- **FR-1:** (F3.1.3) Record topic applicability on a task as applied or not applicable with a reason. Keep `depth --topic ID` as applied and add `depth --topic-na ID=REASON` stored as an optional field of the existing depth metadata. Add a read-only `topics TASK` report that lists each topic of the active profiles with its disposition. For UI work, meaning an active frontend or mobile profile or affected paths matching their applicability, the design topics default to applied and an unrecorded design topic is reported as an advisory in `status` and `spec-check`. Quick (L0) never removes a design topic. No new gate is added.
- **FR-2:** (F3.2.2) Add bundled `backend`, `mobile` and `frontend` profiles that follow the existing profile schema with applicability, topics, suggestions, diagrams, verification and failure cases. The frontend and mobile profiles also cover UI/UX, visual and interaction design, accessibility, interaction states and responsive behavior. Their guidance states that, when the user delegates design, the agent produces a coherent, usable interface within the project's design system and approval boundaries, and that rendered-result verification is recorded in TESTING as a required check kept apart from code tests. Unavailable visual evidence is recorded as Not Verified or Blocked. Profile loading and activation behave as for the generic profile.
- **FR-3:** (F4.2.2) Add business-context topics (problem, users, business rules, goals and success metrics, MVP versus future, failure impact) and technical-context topics (existing system, architecture, team, technologies, integrations, data, environment, scale, security and legal constraints, budget) to the generic profile, each with a question and reason. Add discovery-interview instructions. For UI work, discovery reviews supplied designs or existing screens before implementation and runs a design interview. Each design problem is recorded as a `Q` record with key `design-<n>`, the problem as text, and the principle broken, severity and proposed fix in the rationale. Only questions that code, design files or records cannot answer are asked.
- **FR-4:** (F5.5.1) Add engineering-partner instructions: challenge conflicts with evidence, expose risks, offer realistic alternatives, explain future impact, give a recommendation first, and avoid sycophancy and ceremonial disagreement. Define the mentor overlay brief, standard and deep as presentation lengths that default from the task's Quick, Standard or Deep experience and are not a new setting or persisted state. Recommendations on UI or engineering choices state alternatives, trade-offs, claim types and how each will be verified. UI output is never presented as verified before the rendered result is checked. Material risks, uncertainty and required approvals stay visible at every length.

**Out of scope (do NOT build):** New stages, gates, approval types or record families; rendered-result tooling or an evaluation harness (F3.4.2, F4.5.1); ADR lifecycle and conflict blocking (Phase 5); enforcement of profile minimum depth beyond existing rules; automatic design generation; Scenario H.

**Affected requirements:** F3.1.3, F3.2.2, F4.2.2 and F5.5.1 in the phase files; the F3.1.1 registry and F3.2.1 generic profile contracts stay compatible.

**Impact notes:** The bundled profile directory, the generic profile, the depth metadata validator, the `topics` report in the command line, the specification check advisory, the stage reference guidance and the usage guide change. Tasks and projects without the new optional fields read as before.

**Relevant questions:** Not applicable — no blocking question remains open; the design-problem record format reuses the existing question ledger, so no new store contract needs an owner decision.

---

## 2. Edge Cases

| ID | Scenario | Expected Behavior |
|----|----------|-------------------|
| EC-1 | A UI task records no disposition for a design topic | `status` and `spec-check` show an advisory naming the topic; nothing is blocked. |
| EC-2 | A topic is marked not applicable without a reason, or with a secret-like reason | Refused with an explanation; nothing is recorded. |
| EC-3 | A task is Quick (L0) and UI work | Design topics stay applied unless a reason is recorded. |
| EC-4 | Mixed components activate backend and frontend profiles | The report merges their topics by stable ID, shows each source profile and never silently drops a topic. |
| EC-5 | A selected profile is missing, modified or invalid | The report names the profile and falls back to the generic topics, as in profile activation. |
| EC-6 | No rendered result or design file is available | Visual verification is recorded as Not Verified or Blocked; UI output is not described as verified. |
| EC-7 | A project has older depth metadata without topic dispositions | It reads unchanged and is not rewritten by a read command. |

---

## 3. Constraints (must NOT change)

- **Protected files / modules:** Historical records, approved snapshots, task history and the installed managing engine.
- **Public contracts:** The profile schema v1, profile activation, depth and minimum-depth rules, existing `depth` options, spec and plan gates and the question ledger format.
- **Allowed packages:** Python 3.9 standard library.
- **Architecture:** Profiles stay declarative JSON plus guidance files; engine changes are limited to the depth metadata validator, the `topics` report and the advisory.
- **Scope:** Only the four features above.
- **If anything is unclear:** Seek owner review if a contract needs a new record family, stage, gate or enforcement.

---

## 4. Acceptance Criteria

- **AC-1:** Given a UI task, when no design topic disposition is recorded, then `topics` and `status` report each as an advisory, and recording applied or not applicable with a reason clears it without any gate.
- **AC-2:** Given repositories with backend, mobile and frontend components, when profiles are proposed and activated, then each bundled profile validates against the schema, and frontend and mobile include the design topics, delegated-design behavior and the rendered-verification rule.
- **AC-3:** Given the generic profile, when `profiles` and `topics` run, then business and technical context topics appear, and discovery guidance covers design-review recording as `design-<n>` questions with principle, severity and fix.
- **AC-4:** Given the guidance files, when inspected by tests, then partner-behavior sections, the three presentation lengths mapped to experiences, claim-type and verification wording, and the not-verified-before-rendered rule are present.
- **AC-5:** Given older tasks and profiles, when read, then they behave exactly as before and nothing is rewritten.

**Done when:**
- [ ] Plan and tests cover applicability records, the report and advisory, profile validation and activation, generic topics, guidance structure and legacy reads
- [ ] Instructions, usage guide, reference guidance and golden help are updated
- [ ] Full suite, privacy scan, Ruff, Mypy and supported-platform CI pass on the exact candidate
