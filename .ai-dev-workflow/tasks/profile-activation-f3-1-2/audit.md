# Audit: F3.1.2 Confirmed Profile Activation

**Review independence:** independent agent
**Reviewer:** Dedicated independent Codex source reviewers
**Reviewed scope:** Activation and setup guard, tests, help and usage against e2aebc3; final correction reviewed at 38856ba.

## Dimensions

Review and selection preserve stable ID, origin, exact profile digest, configuration revision and observed component evidence. Confirmed selection invalidation asks for a new review. Setup and confirmation share one lock. Independent recheck returned GO.

## Project standards checklist

Verified the existing registry path guarantees, explicit confirmation, read-only preview, unchanged check configuration and shared locking with setup.

## Findings

| ID | Severity | Dimension | Finding | Location | Disposition | Notes |
|---|---|---|---|---|---|---|
| F-1 | Important | Fallback | Valid project generic did not produce a suggestion. | Profile proposal | Fixed | Use the effective profile with reviewed origin and digest. Invalid generic shows an actionable issue. |
| F-2 | Important | Concurrency | Config could change during confirmed profile resolution. | Resolver | Fixed | Conditionally return the reviewed selection only after rereading the config revision. |
| F-3 | Important | Lock path and compatibility | Setup lock routing could create project record locks before validation and affect the Git ignore contract. | Setup and activation guard | Fixed | Confirm validates config first. Setup and activation share the existing acquisition primitive inside the checked private Git directory. The focused regression and independent recheck passed. |

## Remediation log

The first candidate failed the existing Git exclude compatibility test on CI. The Git-private configuration lock restored its historic behavior. A run on the prior source completed after correction and the managing engine labeled its failure with the later workspace fingerprint. Treat that run as intermediate evidence based on checkout chronology. Final evidence was collected in a separate run on the fixed commit.
