# Discovery and dependencies

## Discovery (stage 1)

Do not write code. First understand what the user wants to achieve.

Inspect, as far as the task needs:

- the user's request and anything they attached;
- the project's specification template and engineering standards (`standards` in `config.json`, `PROJECT.md`);
- the relevant existing code, related features and their patterns;
- existing business rules, API clients, data models and tests;
- `git status`: which files already have uncommitted changes (they are not yours).

Answer for yourself:

1. What problem are we solving?
2. What outcome does the user expect?
3. What should the end user experience?
4. What existing behavior must stay unchanged?
5. What is in scope?
6. What is explicitly excluded?
7. Which modules or systems may be affected?
8. What important information is missing?

**Questions.** Ask only what materially affects the spec or the implementation and cannot be answered by reading the
code. Keep questions short, group related ones, never repeat a question the user already answered. Never silently
invent requirements, business rules, UI behavior or backend behavior (a number you propose is recorded as a
proposed target with its basis, never as an agreed value); if something is unclear, clarify it before
relying on it.

Use the ledger: `workflow.py questions next --task <task>` shows what is worth asking before the next approval,
`questions discover --task <task>` lists profile topics you have not asked as candidates, not questions to put
to the user (`--record` records only the core four; record any other candidate with `questions ask` only when it
is relevant and the code cannot answer it), and `questions check` finds
repeats, contradictions and answers that need a second look after a record changed. Record what the code
answers with `derive` and show it to the user for correction. When the user does not know, offer an assumption
or a deferral. When the answer belongs to a designer, backend developer, product owner, QA, DevOps or security,
run `questions unknown` to produce a ready-to-forward message with the context, the exact missing items, why
it matters, the options with effects and a recommendation. Ask again only when a record the answer depended on
has changed, and name it with `--because`.

### Discovery interview

Run `workflow.py topics <task>` to see the topics of the active profiles and whether each applies. For a feature or an
unfamiliar area, cover the **business context** (`problem`, `users`, `business-rules`, `goals-metrics`, `mvp-scope`,
`failure-impact`) and the **technical context** (`existing-system`, `architecture`, `team`, `technologies`,
`integrations`, `data`, `environment`, `scale`, `security-legal`, `budget`) of the generic profile, plus the topics of any
backend, mobile or frontend profile. Answer each from the code, design files and records first, and ask the user only
what those cannot answer and what changes the spec or its verification. Scale the interview to the task's depth:
Quick asks only what changes the work. Record each topic that does not apply with a reason
(`depth <task> --topic-na ID=REASON`); never skip one silently.

### Design review (UI work)

When the task changes UI, review any supplied design, screenshot or existing screen **before implementation**, then run
a short design interview. If a supplied design cannot be opened, ask for exports. Check the user's task and flow,
hierarchy and consistency with the design system, accessibility, interaction states (loading, empty, error, offline,
success, disabled), responsive behavior, and localization or right-to-left needs.

Record each design problem as a question with the key `design-<n>` (`design-1`, `design-2`, continuing the numbers
already used), the problem as the text, and the principle broken, the severity and the proposed fix in the rationale:

```
workflow.py questions ask design-1 "The save button has no disabled or loading state." --type requirement \
  --why "Principle: visible system status. Severity: high. Fix: add disabled and loading states." \
  --impact high --needed-by SPEC_APPROVAL
```

Ask the user only the design problems that need a decision. When a design owner has to answer, forward the problem with
`questions unknown <id> --owner designer ...` and show the ready-to-forward message. Never present your own design
choices as approved; when the user delegates design, follow the delegated-design rule of the frontend or mobile
profile guide.

Record the result:

```
workflow.py discover <task> --inspected <path> <path> … --summary "<goal, scope, exclusions, affected areas>"
```

## Dependencies (stage 2)

Work out exactly which external information, resources or decisions this task needs. This is not a fixed
questionnaire: request only what this task actually needs, and nothing the code already answers.

Record each one in `dependencies.md`:

| Field | Values |
|---|---|
| Type | ui, backend, data, platform, security, third-party, decision, environment, other |
| Class | **Blocking** (required before its gate), **Non-blocking** (helpful, not essential), **Verified** (confirmed with reliable evidence), **Not applicable** |
| Gate | for Blocking items, the stage it stops: `spec`, `plan`, `implementation` or `completion` |
| Owner | who must provide it: the user, the backend developer, design, … |

If nothing external is needed, write `No dependencies identified — <reason>.` instead of the table.

### UI and UX

If the change touches UI, decide whether it needs Figma designs, screenshots, existing design references, images or
other assets, interaction specifications, responsive layout rules, or platform-specific behavior. Also identify the
loading, empty, error, success, disabled and selection states, navigation behavior, accessibility requirements, and
localization or right-to-left needs that apply.

If required design information is missing, ask for it. If you cannot open a supplied Figma file, ask for screenshots
or exports. Never present your own design decisions as approved. If existing components and established patterns
already cover the need, reuse them without asking for a new design.

### Backend and API

Inspect the existing API code and documentation first. Then decide which of these are actually unclear for this
task: endpoint paths, HTTP methods, authentication, authorization, request parameters, request payloads, response
models, error codes, validation, pagination, sorting and filtering, WebSocket or realtime events, realtime
synchronization, file uploads, state transitions, idempotency, retry behavior, backward compatibility.

Never fabricate endpoints, fields, response shapes or backend behavior, and never substitute guessed contracts or mock
responses for real requirements. A prototype using clearly labelled mock contracts is allowed only if the user
approves it separately, and it is never presented as a production integration.

When backend information is missing, write a ready-to-forward message in the dependency's section under
`**Message to send:**`, and show it to the user in a copyable block:

```text
Hi <name>,

We're implementing <feature> in <app>: <one or two sentences of context>.

To finish the spec we need:
1. <specific question, e.g. "Which endpoint returns the user's favorites, and is it paginated?">
2. <specific question>

Could you share an example request and response for <endpoint>, including the error responses (status codes and
body) for <cases>?

Thanks!
```

Then stop at that dependency's gate and wait. When the user brings the answer: paste it under
`**Answer received:**`, check it for contradictions and gaps, decide whether every blocking question is answered,
update the spec, change the Class to Verified with the evidence, and ask follow-up questions only if necessary.

### Other dependencies

Only when they apply: database changes and migrations, third-party SDKs, payments, device permissions, security
requirements, push notifications, background services, Android or iOS constraints, deep links, feature flags,
analytics and monitoring, environment configuration, compatibility requirements, external service behavior.

## When something blocks the work

Say it plainly, starting with a status line, then four points:

```
BLOCKED — Awaiting backend API contract

Missing: the response shape and error codes for GET /favorites.
Why it matters: FR-3 and EC-2 depend on it; the spec cannot be approved without it.
Who provides it: the backend developer (message ready above).
Next: once you paste their answer, I'll update the spec and continue.
```
