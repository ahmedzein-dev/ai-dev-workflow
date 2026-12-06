# Phase 3 — Engineering Domain Profiles & Adaptive Depth (target v1.3.0) · MVP

**Status:** In progress under D-046. F3.1.1, F3.1.2, F3.2.1, F3.3.1, F3.3.2, F3.3.3, F3.3.4 and F3.4.1 are Completed (8 / 13).

## Goal

Give agents curated, extensible engineering knowledge per domain, separate from technology adapters and from the
core, and scale the depth of the process to the task so small changes stay light and critical ones get real analysis.

## Scope

Profile format and registry (built-in and project-local); profile activation from detection plus user confirmation;
built-in profiles (generic, backend, mobile, frontend first; cloud-devops, AI, distributed systems, data, security and
the discovery part of forward-deployed next); decision guides, trade-off guides and failure-pattern references;
adaptive depth levels L0–L3 with a recorded classification, user override and a depth policy that sets required
artifacts per mode.

## Out of scope

Running any profile code (profiles are data); semantic grading of answers; modes other than `feature` (Phases 5–7).

## Existing capabilities to keep

Template rules (mandatory / judgment / advisory) and the "record a decision on each advisory question" pattern —
profiles reuse it for topic applicability.

## Requirements

1. Technology adapters, domain profiles and the workflow core stay separate; a project can activate several profiles.
2. Adding or customising a profile needs no core change (`.ai-dev-workflow/profiles/`).
3. Each profile defines discovery topics, questions, decision triggers, considerations, trade-offs, spec sections,
   planning needs, recommended diagrams, verification needs, risks and failure cases.
4. Profiles are references: the agent records which topics applied and why others did not.
5. Depth is proposed with reasons, shown at the first gate, can be changed within permitted policy, and never removes core gates. An impermissible change is refused with an explanation.
6. Unknown domains work through the generic profile plus custom rules.
7. Users see Quick, Standard or Deep over L0–L3 (D-043). Standard resolves to one recorded L1 or L2 level under the existing policy, with the reason accessible. Labels cannot bypass profile minimums, security, approvals or required checks.

## Dependencies

Phase 1 (detection, registries), Phase 2 (gate table, record store).

## Technical decisions (proposed)

D-021 record model, D-025 depth levels, D-026 profile format. Details: [ENGINEERING_INTELLIGENCE.md §7, §9](../ENGINEERING_INTELLIGENCE.md).

## Implementation tasks

| ID | Feature | Pri | Effort | Depends on | MVP |
|---|---|---|---|---|---|
| E3.1 | **Profile system** | | | | |
| F3.1.1 | Profile format (`profile.json` + Markdown guides), JSON Schema, registry, project-local overrides | P0 | M | F1.2.1 | ✔ |
| F3.1.2 | Profile activation from detected components and the user's confirmation; several profiles per project | P0 | S | F3.1.1, F1.1.1 | ✔ |
| F3.1.3 | Topic applicability records (applied / not applicable with reason) Design topics are applied for UI work unless a reason is recorded; Quick does not remove them. | P1 | S | F3.1.1 | ✔ |
| E3.2 | **Built-in profiles and knowledge** | | | | |
| F3.2.1 | `generic` profile (fallback for any domain): business, technical, functional and non-functional topics | P0 | M | F3.1.1 | ✔ |
| F3.2.2 | backend, mobile, frontend profiles (brief 2 §7 contents) Frontend and mobile profiles also cover UI/UX, visual and interaction design, accessibility, interaction states and responsive behavior; when the user delegates design, the agent produces a professional, coherent, usable interface within the project's design system and approval boundaries, and rendered-result verification is recorded in TESTING separately from code tests (D-047). | P0 | L | F3.2.1 | ✔ |
| F3.2.3 | cloud-devops, ai-engineering, distributed-systems, data-engineering, security, fde-discovery profiles | P1 | L | F3.2.1 |  |
| F3.2.4 | Decision guides, trade-off guides, architecture patterns, failure-pattern references (Markdown, sourced) | P1 | L | F3.1.1 |  |
| E3.3 | **Adaptive depth** | | | | |
| F3.3.1 | Depth levels L0–L3: proposal with signals and reasons, permitted user change, shown at the first gate, resolved level recorded | P0 | M | F2.1.1 | ✔ |
| F3.3.2 | Depth policy: required artifacts per depth and mode, enforced by the gate table | P0 | M | F3.3.1 | ✔ |
| F3.3.3 | Profile minimum-depth rules (paths, topics): refuse a level below a mandatory minimum with an explanation; warn for non-mandatory under-depth signals | P0 | S | F3.3.2 | ✔ |
| F3.3.4 | Quick / Standard / Deep over L0 / L1–L2 / L3 (D-043): recommend with reasons, resolve Standard to one recorded L1 or L2 level, expose that reason on demand, and allow one-command changes only within policy. Refuse an impermissible change; labels never bypass mandatory gates or checks | P0 | S | F3.3.2, F3.3.3 | ✔ |
| E3.4 | **Validation and docs** | | | | |
| F3.4.1 | Eval fixtures: Scenario F (small bug fix stays L0/L1, no HLD or ADR) and Scenario I (unknown domain via generic profile). Scenario F also measures UX-A outcome and user effort against the F1.7.1 baseline, recording any confirmed complexity regression | P0 | M | F3.3.4, F1.7.1 | ✔ |
| F3.4.2 | Docs: profiles guide, depth guide, writing a custom profile Includes the design topics and how to write a designer message. | P0 | M | all | ✔ |

## Acceptance criteria

- AC-1: A project activates backend + distributed-systems + AI profiles together; topics from each appear, with no core change.
- AC-2: A custom profile in `.ai-dev-workflow/profiles/` is picked up without editing engine code.
- AC-3: Scenario F: a typo fix is classified L0, requires no HLD/LLD/ADR, and keeps both approval gates.
- AC-4: Scenario I: an unsupported domain gets generic topics and custom rules end to end.
- AC-5: A depth below a mandatory profile minimum is refused with a reason; a permitted depth below non-mandatory risk signals is warned at the gate. Quick cannot bypass security, approvals or required checks.
- AC-6: Scenario F's UX-A measures outcome and effort at Quick against the F1.7.1 baseline; a confirmed complexity regression is recorded in the usability register, while every gate and check still holds (F3.3.4, F3.4.1).
- AC-8 (D-047): Each frontend and mobile profile topic for existing-UI review, flows, visual design, interaction states, accessibility and responsive behavior has a question, a finding type, a verification method and a named source principle (for example WCAG 2.2, Nielsen's usability heuristics, platform design guidelines). When the user delegates design, instructions require a professional, visually coherent and usable interface that keeps the existing design system, accessibility, states, responsive behavior and approval boundaries; rendered-interface verification (screenshots at declared viewports, accessibility scan) runs as required checks in TESTING, is recorded apart from code-test results, and unavailable visual evidence is recorded as Not Verified or Blocked with the reason. A new visual language, dependency or scope needs approval. AUDIT reviews the rendered evidence beside the code diff and records a finding when a UI change has none.
- AC-9 (D-047): A task whose planned paths or recorded intent touch UI applies the design topics; marking one not applicable needs a recorded reason and Quick does not remove them.
- AC-7: Standard resolves to exactly one recorded L1 or L2 level under the existing policy; the user can see its reason on demand without learning the distinction for ordinary tasks (F3.3.4).

## Testing strategy

Schema tests for profiles; registry tests (built-in vs project override); depth policy tests per level; deterministic
eval checks on recorded scenario runs.

## Risks

Profiles turning into bureaucratic checklists (mitigated by applicability records and depth); profile maintenance
(R-07); agents gaming depth downward (mitigated by signals, warnings and the user seeing the level).

## Estimated effort

About 5–7 weeks (most of it profile content).

## Migration requirements

Existing tasks get depth `unclassified` and behave as today; new tasks classify depth.

## Documentation changes

`docs/profiles.md`, `docs/depth.md`, SKILL.md and references (how to use profiles and depth).

## Rollback plan

Disable profiles and depth policy per project; the feature workflow continues as in v1.2.

## Completion evidence

Test results, eval results for Scenarios F and I, phase review approved by the owner.
UX-A eval result against the baseline.
