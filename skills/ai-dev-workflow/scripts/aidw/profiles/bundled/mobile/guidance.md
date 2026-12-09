# Mobile engineering guidance

Answer from the code, supplied designs, existing screens and records first. Ask only what they cannot answer and what changes the work or its verification.

## Considerations

Apply the design topics to every changed screen: UI/UX design, visual and interaction design, accessibility, interaction states and responsive behavior. Also consider navigation and lifecycle, offline behavior, permissions and privacy, platform conventions, device limits, local data, release compatibility and localization. Topics that do not apply are recorded as not applicable with a reason (`depth <task> --topic-na ID=REASON`); for UI work the design topics default to applied, even in Quick, until a reason is recorded.

## Design work and delegated design

When a design is supplied, review it before building and record each problem as a design question (see the discovery reference). When no design exists, use the closest existing screen and the design system. When the user delegates design ("you decide"), produce a coherent, usable interface within the project's design system and approval boundaries: reuse existing components and tokens, cover every interaction state, meet accessibility expectations, and ask before adding a new component, style, dependency or brand element. State the choices made and why, so the user can accept or change them.

## Trade-offs

Compare reusing an existing component with building a new one, the simplest flow with a richer one, and consistency with the current product against an improvement that needs a design decision. State what each option costs in effort, risk, accessibility and maintenance, and recommend one. Mark each claim as observed, inferred or assumed.

## Risks

Layouts that break on other devices, text sizes or languages, missing states, stuck permission refusals, lost state on interruption, incompatible app and API versions, and inaccessible controls. For each material risk state how it is detected and how it is reversed.

## Rendered-result verification

Verification of how the interface looks and behaves is a required check recorded in TESTING, kept apart from code tests: passing tests and a clean build do not show that the screen looks right. Render or capture the real result at the stated sizes and states, and compare it with the design source. If no rendered result or design file is available, record the visual check as Not Verified; if something outside the task prevents it, record it as Blocked. Do not describe UI output as verified before the rendered result has been checked.
