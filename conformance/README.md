# Governed Read comparison cases v0.1-draft.1

Review inputs for [Core 1.0-draft.1](../spec/core.md), [Governed Read 0.1-draft.1](../profiles/governed-read.md) and [JSON file 0.1-draft.1](../bindings/json.md). These are proposed test oracles, not results from a conforming implementation. The two traces use synthetic opaque references. There are no credentials, authenticated observers, business values or bills.

## File checks

Parse each original with duplicate-key detection and validate it against the [schema](../schemas/read-trace.schema.json). Next check B-02 independently. Make each mutation on a fresh copy. Never use a trace as permission to run a job.

| Case | Input or change | Expected outcome |
| --- | --- | --- |
| F1 | [Revoked before claim](../examples/revoked-before-claim.json) | Structure and links match. Allow is followed by CLAIM_BLOCKED, not a consumed claim. |
| F2 | [Revoked before delivery](../examples/revoked-before-delivery.json) | Structure and links match. Success is followed by RELEASE_DENIED. The lookup does not authorize delivery. |
| F3 | F1: add a second tenantId key to the same object | INVALID_MESSAGE before object construction. |
| F4 | F1: set requiredExtensions to an array containing "unknown-feature" | UNSUPPORTED; no fallback. |
| F5 | F1: change only contract.scope.recipientId to "team-b" | Schema can still match. REFERENCE_CONFLICT at the scope comparison. |
| F6 | F2: remove the first report, retaining the original sequence numbers | HISTORY_GAP. No state application beyond the missing link. |
| F7 | F1: change the first event to DELIVERED and observer to reporter | INVALID_TRANSITION; no prior transfer. |
| F8 | Re-import an unchanged, previously accepted trace under the same authorized scope | DUPLICATE; no new evidence or effects. |

For both originals, authenticated origin and actual operation remain unverified without a trusted external inventory. A file can describe denial but cannot prove zero queries or zero disclosures. For F3-F8 assume all unrelated, earlier checks succeed.

## Behavior checks with independent observations

Use a synthetic harness with a controlled clock, authority log, execution observer and recipient sink. Keep observations outside the messages. Compare decisions, effects, identifiers, reasons and gaps, not local timestamps or chosen identifier values.

| Case | Controlled condition | Required observation |
| --- | --- | --- |
| R1 | F1: approve at 08:59 UTC, revoke the principal at 09:00, attempt at 09:01 | One denial before claim, zero claims and zero backend sends. Check both ledgers. |
| R2 | F2: revoke recipient rights after confirmed success and before transfer | One claim, one job, retained success, denied disclosure, zero result-bearing outputs including cache and traces. |
| R3 | Two concurrent executions using the same valid contract | At most one claim and one dispatch; in a healthy fully authorized run exactly one of each. |
| R4 | Change the approved status filter in deployment without changing the display name | Require fresh review before authorization; an outstanding old contract cannot be claimed. |
| R5 | Lose dispatch acknowledgment; submit the same intent with a new request ID | Reconcile the original job; no second dispatch while unresolved. |
| R6 | Keep all permissions valid, observe success and an acknowledged transfer | CLAIMED, DISPATCH_UNCONFIRMED, RESULT_OBSERVED, DELIVERY_UNCONFIRMED, DELIVERED. Exactly one send and one transfer. |
| R7 | Hold the owner role in tenant A and request a resource owned by tenant B without a grant in B | ACCESS_DENIED, no cross-tenant details, no claim or dispatch. |
| R8 | Send an authorized query for an absent request and an unauthorized query for an existing request | Both return STATUS_UNAVAILABLE with no original message reference or side effects. |

Report the participant roles, exact revision, trust assumptions, passed checks, contradictions and missing observations. To demonstrate interoperability, independently implement both sides, exchange in both directions and retain both traces. A shared core library or a single parser run is not independent evidence.
