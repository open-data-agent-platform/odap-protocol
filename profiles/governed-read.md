# Governed Read v0.1-draft.1

Required first profile of [Core v1.0-draft.1](../spec/core.md). This candidate deliberately narrows the operation so two independent implementers can compare behavior before adding more query languages.

## GR-01. One approved count

One request authorizes at most one read-only COUNT_ROWS on one released resource. Count rows for the verified tenant, matching the exact status parameter and a half-open UTC time window [start, end). Missing tenant, status or timestamp never matches. No joins, arbitrary SQL or write effects. The release fixes the source, revision, definition and dependencies, row grain, unit, window and allowed status. The action must match it exactly. Enforce one attempt and at most one aggregate result row. The approval cannot delegate a broader action.

For a valid, authenticated request, deny a forbidden action or missing required grant first; hold when required observations cannot be obtained; require review for a changed meaning or approval basis; otherwise allow only when every obligation is enforceable. A contract is valid for one request, one action and one recipient. Expiry at the check instant is a failure. Recheck again at claim and dispatch. The executor must prevent two concurrent callers from spending one authorization, including across process restarts.

## GR-02. Evidence and delivery

The initial state is the decision with no claim, dispatch, job, result, disclosure or delivery. Only allow can start the execution path. Each event below appends a receipt and a report. An unlisted transition is invalid. States not changed by a row persist. The source column identifies the required observer; the reporter must verify the observer's authority before accepting a fact.

| Event | Required state | Source and effect |
| --- | --- | --- |
| CLAIM_BLOCKED | Allowed, no claim | Executor: precondition failed. Terminal for this attempt; no claim consumed. |
| CLAIMED | Allowed, no claim, final checks pass | Executor: durable, exclusive claim consumed once. |
| CLAIM_UNKNOWN | Allowed, no claim locally confirmed | Executor: claim acknowledgment lost. Suspend; may already have dispatched. |
| CLAIM_FOUND | Claim unknown | Reporter: confirm original claim only. Dispatch remains unknown; do not send. |
| CLAIM_EXCLUDED | Claim unknown | Reporter: authoritative exclusion of claim and dispatch. No reuse of this attempt. |
| DISPATCH_BLOCKED | Claimed and definitely not sent | Executor: checks changed. Stop; no restoration of authority. |
| DISPATCH_UNCONFIRMED | Claimed, no previous dispatch, checks pass | Executor: durably reserve the single send before attempting it. Outcome unknown. |
| JOB_ACCEPTED | Dispatch unknown | Reporter: provider confirms original job is pending. |
| CANCEL_REQUESTED | Dispatch unknown or job pending, not already requested | Executor: request cancellation. No assumed outcome; prohibit disclosure. |
| JOB_FAILED / JOB_CANCELLED | Dispatch unknown or job pending | Reporter: confirmed terminal provider outcome, no result delivery. |
| RESULT_OBSERVED | Dispatch unknown or job pending | Reporter: original job succeeded; result origin confirmed within the trusted boundary. |
| RESULT_UNOBSERVED | Dispatch unknown or job pending | Reporter: success observed but result origin unavailable. No disclosure. |
| RESULT_RECOVERED | Successful job with missing result | Reporter: same job and result source verified. Do not rerun. |
| RELEASE_DENIED | Successful job, no disclosure decision | Discloser: record refusal without erasing execution. No delivery. |
| DELIVERY_UNCONFIRMED | Result available, no prior disclosure decision or cancellation, current checks pass | Discloser: reserve the only permitted transfer before sending. No retry on uncertainty. |
| DELIVERED | Delivery unconfirmed | Reporter: authorized receiver confirms that transfer. |

At each transition require the original scope, action and version. Lost replies do not justify redispatch. A verified terminal observation of the original job can resolve an unknown dispatch without an intermediate JOB_ACCEPTED. A cancellation request remains part of history even if success is later observed.

Before any result leaves the trusted boundary, independently verify current recipient, purpose, authorization, applicable release and actual version used. On failure, withhold every result-bearing channel including direct return, caches, retries, logs and traces. Record RELEASE_DENIED, not JOB_FAILED. If a transfer may already have occurred, record uncertainty rather than claiming it was prevented.

## GR-03. Accounting and inspection

For this profile the only required budget unit is one read attempt. A blocked claim consumes none; a confirmed claim consumes one even if dispatch is subsequently stopped. Unknown consumption must not free a reservation. A monetary price is not implied. Monetary settlement extensions and bulk export are out of scope.

Inspect only within the authorized tenant, actor scope and original request. Require the current right to inspect, independent of historical execution rights. StatusQuery never claims, reissues or dispatches. If a claim acknowledgment was lost and the intent cannot be recovered locally, an explicit null intent is permitted for lookup only under a unique authorized request match. All other missing or ambiguous references fail closed.

See the [file binding](../bindings/json.md) and [comparison cases](../conformance/README.md).
