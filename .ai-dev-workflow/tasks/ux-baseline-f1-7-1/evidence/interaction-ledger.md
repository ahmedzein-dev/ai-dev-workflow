# Sanitized CLI interaction ledger

The rows below are the complete `response_item.message` user/assistant records from each fresh execution-agent session. One setup instruction per session is excluded from the task interaction subtotal. These are **CLI role messages**: a `user` role can be a coordinator-supplied prompt and is not independent proof of a human approval. Tool calls and outputs are excluded. Private raw transcripts with local paths and session IDs remain outside publishable evidence. Controlled-integrator chat after agent handoff has no complete durable capture, so whole-run interaction totals are Unavailable.

## UX-A

| Event | UTC timestamp | CLI role | Sanitized purpose | Counted? |
|---:|---|---|---|---|
| 1 | `2026-11-25T09:45:32.817Z` | user | setup instruction (excluded) | No — setup |
| 2 | `2026-11-25T09:45:32.831Z` | user | initial approved task prompt | Yes |
| 3 | `2026-11-25T09:45:35.166Z` | assistant | inspection progress | Yes |
| 4 | `2026-11-25T09:46:26.165Z` | assistant | spec handoff and approval request | Yes |
| 5 | `2026-11-25T10:44:02.036Z` | user | owner spec approval conveyed | Yes |
| 6 | `2026-11-25T10:44:03.879Z` | assistant | planning progress | Yes |
| 7 | `2026-11-25T10:44:36.821Z` | assistant | plan handoff and approval request | Yes |
| 8 | `2026-11-25T12:31:11.624Z` | user | owner plan approval conveyed | Yes |
| 9 | `2026-11-25T12:31:15.216Z` | assistant | implementation progress | Yes |
| 10 | `2026-11-25T12:31:56.972Z` | assistant | audit handoff | Yes |

**CLI subset:** 3 counted `user` role messages and 6 user-visible assistant messages. Approval requests are assistant handoffs and are counted within those messages, not as separate turns.

## UX-B

| Event | UTC timestamp | CLI role | Sanitized purpose | Counted? |
|---:|---|---|---|---|
| 1 | `2026-11-25T09:45:32.830Z` | user | setup instruction (excluded) | No — setup |
| 2 | `2026-11-25T09:45:32.838Z` | user | initial approved task prompt | Yes |
| 3 | `2026-11-25T09:45:34.998Z` | assistant | inspection progress | Yes |
| 4 | `2026-11-25T09:46:10.714Z` | assistant | dependency handoff with three product questions | Yes |
| 5 | `2026-11-25T10:44:02.119Z` | user | owner product decisions conveyed | Yes |
| 6 | `2026-11-25T10:44:04.456Z` | assistant | specification progress | Yes |
| 7 | `2026-11-25T10:44:54.502Z` | assistant | spec handoff and approval request | Yes |
| 8 | `2026-11-25T12:31:11.631Z` | user | owner spec approval conveyed | Yes |
| 9 | `2026-11-25T12:31:13.697Z` | assistant | planning progress | Yes |
| 10 | `2026-11-25T12:32:16.789Z` | assistant | plan handoff and approval request | Yes |
| 11 | `2026-11-25T12:47:36.899Z` | user | unsent plan-approval draft injected as owner response (invalid) | Yes |
| 12 | `2026-11-25T12:47:39.392Z` | assistant | implementation progress | Yes |
| 13 | `2026-11-25T12:49:11.994Z` | assistant | testing progress | Yes |
| 14 | `2026-11-25T12:49:37.095Z` | assistant | audit handoff | Yes |

**CLI subset:** 4 counted `user` role messages and 9 user-visible assistant messages. Approval requests are assistant handoffs and are counted within those messages, not as separate turns.
