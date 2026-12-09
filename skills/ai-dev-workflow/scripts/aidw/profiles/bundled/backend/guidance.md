# Backend engineering guidance

Answer from the code, configuration, schema and records first. Ask only what they cannot answer and what changes the work or its verification.

## Considerations

Check the contract (endpoints, messages, events), stored data, authentication and authorization, input validation, failure and retry behavior, observability, performance limits, privacy and the release path. Name who calls the service and who owns each dependency. Treat topics that do not apply as not applicable with a reason (`depth <task> --topic-na ID=REASON`); do not silently skip them.

## Trade-offs

Compare the smallest compatible change with a cleaner one that needs a migration or a coordinated release. Prefer additive, reversible changes. State what each option costs in complexity, risk, effort and operational load, and recommend one.

## Risks

Data loss or corruption, duplicate effects from retries, lock contention during a migration, broken older callers, missing permission checks, leaked personal data in logs, and failures that spread across services. For each material risk state how it is detected and how it is reversed. Mark claims as observed, inferred or assumed, and record anything not exercised as Not Verified.
