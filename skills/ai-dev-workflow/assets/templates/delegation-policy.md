# Delegation Policy

> Written by `workflow.py decisions policy init`. Edit it, then have the owner approve it with
> `workflow.py engineering-approvals review single:baseline:.ai-dev-workflow/engineering/delegation-policy.md`.
> Any edit after approval makes the approval stale, and delegated decisions are refused until it is approved again.

## Consequential decisions (always need the owner's explicit approval)

A decision is consequential when any of these tests applies (D-023). Record the tests that apply with
`decisions classify ID --class consequential --test NAME`.

- `hard-to-reverse`: undoing it later costs a migration, a rewrite or lost data.
- `crosses-components`: it changes how two or more components interact.
- `affects-data`: it changes stored data, its schema, retention or ownership.
- `security`: it changes authentication, authorization, secrets or the attack surface.
- `cost`: it changes running, licensing or vendor cost.
- `public-contract`: it changes an API, file format, command or other contract that others depend on.
- `conflicts-with-requirement`: it conflicts with a recorded requirement.
- `profile-marked`: an active engineering profile marks this kind of decision as always consequential.

## Decisions the agent may take under this policy

Everything else may be delegated. The agent records it with `decisions delegate ID --reason TEXT`, the next
`decisions present` lists it once for the owner to veto, and a veto is `decisions status ID rejected --evidence
"<the owner's words>"`. Delegated decisions are never approved as members of a decision set.

Examples the owner accepts as delegated (edit this list):

- internal naming of functions, variables, files and modules;
- a library inside the approved technology stack;
- the shape of a local refactor inside one component.

## Owner notes

(Add project-specific limits here, for example decisions that must never be delegated.)
