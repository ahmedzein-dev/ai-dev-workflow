# Generic engineering guidance

Use the project and task records to answer questions first. Ask only when an applicable unknown can change the work or its verification.

## Small correction

Example: correct a label. Confirm the affected text and location, preserve existing behavior, and verify the rendered result. Consider related platforms or languages only where the change applies.

## Unfamiliar domain

Identify who needs the result, the expected behavior, constraints and relevant failure paths. Check the stack, public interfaces, data and dependencies before proposing a change. Turn applicable reliability, privacy or safety requirements into observable checks. Keep examples and assumptions separate from approved requirements.

## Questions and unknowns

Run `questions next` before asking, and ask only what it lists. Record answers found in the code as derived and show them for correction. When the user does not know, offer an assumption or deferral, and when someone else owns the answer use `questions unknown` to prepare a message with context, missing items, why it matters, options with effects and a recommendation.

## Business and technical context

For a new feature or unfamiliar area, cover the business context (problem, users, business rules, goals and success metrics, minimum version versus later, impact of failure) and the technical context (existing system, architecture, team, technologies, integrations, data, environment, scale, security and legal constraints, budget). Take answers from the code and records first; ask the owner only what they cannot answer. Skip a topic that does not apply and say why.
