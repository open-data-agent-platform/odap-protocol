# JSON file binding v0.1-draft.1

Applies only to [Core 1.0-draft.1](../spec/core.md) and [Governed Read 0.1-draft.1](../profiles/governed-read.md). This is an offline interchange of one request history, **not an invocation API**. Reading an example or a valid trace must never dispatch work, release data or charge a budget.

## B-01. Parse and select

One file contains one complete JSON object, at most 1,048,576 bytes, UTF-8 without a byte order mark. Reject malformed UTF-8, unpaired surrogate escapes, repeated decoded keys, comments, trailing data and non-JSON numbers. Before interpreting the body, check the exact version tuple and requiredExtensions. The only supported list is empty. Reject missing version fields as INVALID_MESSAGE and unsupported values as UNSUPPORTED. Then validate against the local [Draft 2020-12 schema](../schemas/read-trace.schema.json), without network retrieval, type coercion or default insertion.

IDs use the schema's ASCII alphabet only. Compare strings exactly without folding or trimming. Time strings denote valid Gregorian UTC instants with second precision, years 0001 to 9999, no leap-second notation. Compare instants, not display zones. Each array is ordered. Compare decoded JSON objects by exact key set and values, ignoring member order. Preserve original bytes; equality is not a signature check.

## B-02. Resolve one history

The outer tenantId, requestId and intentId qualify every embedded object and message. Do not detach records without preserving that context. The request message ID is distinct from the business request ID. A message identifier is unique across all four message kinds for the tenant. An object ID is unique within its tenant and kind. Reject duplicate records within a file. Across imports apply CP-06; a new suffix of valid history may be appended but cannot replace an existing prefix.

1. Resolve the release, independently trusted resource tenant, published definition, review and dependency references. Require start < end. The requested target, status and releaseId must match the release for an allow. Check actual deployment separately.
2. The decision replies to request.messageId. Non-allow requires a null contract, null contractId and empty reports. Allow requires one contract. Match the decision's contractId and the contract's decisionId in both directions. Require the same issuer, policyRevision, exact request scope and action, and validFrom <= checkedAt < expiresAt. A conflict is REFERENCE_CONFLICT. An unexpired record alone is not current authority.
3. Each report replies to decision.messageId. Reports start at sequence 1 and increment by one. The first previousReportId and previousReceiptId are null; each later pair refers to the immediately preceding report and receipt. A missing prefix is HISTORY_GAP. Reject contradictory existing links. Match receipt sequence, reportId, decisionId, contractId and releaseId. Times must not precede the decision or decrease along the chain.
4. Apply events in sequence using the profile table. Each event names the transition; reason is a non-authoritative diagnostic ID. Require the specified observer role, a verified reporter and underlying facts for each transition. A claim must be within the contract interval. Reports of later facts can arrive after expiry. The file may end in an unresolved state. No suffix may be inferred.
5. The queries array represents lookups **after** the recorded prefix. Each query replies to request.messageId. Match its intentId to the outer one, except that a null is allowed only for a lost claim acknowledgment at stage claim. Resolve lookupRef against current inspection rights. A STATUS_ONLY outcome references the latest report, or the decision when reports is empty. STATUS_UNAVAILABLE has a null originalMessageId. Neither creates a new event. This archive is restricted to already authorized reviewers, not a response body for an unauthorized caller.

## B-03. Trust and limits

Identifiers ending in Ref reference external records, never executable URLs. Resolve only against the reviewer's already trusted, tenant-scoped inventory. A reference identifies an immutable original, not the caller's description of one. The resolver must verify identity, authority, record identity, scope and provenance independently. Never dereference untrusted remote locations.

- The release references its reviewed definition and dependencies. The grant and delegation records bind the actual actors and scope. The fixed obligations mean tenant/time/status enforcement, exclusive claim and recipient recheck respectively.
- Each observationRef identifies the event source, observation time, relevant checks and their evidence. A claim observation identifies its durable reservation; dispatch must identify that claim. backendRef identifies the original job, execution identity, action, release actually used and provider observation. It is required for a provider outcome. resultSourceRef identifies that job's result origin when available. deliveryRef identifies the original transfer when attempted, with receiver evidence required to confirm it.
- A null denotes no supplied reference. Unknown required facts must also appear in gaps, as distinct identifiers. An outstanding gap cannot advance a state that depends on that fact. A later verified observation can resolve an earlier gap without rewriting its receipt. A missing record is not an affirmative observation.

Use the examples for structural and linkage review. Without trusted external records, report insufficient evidence for origin and any dependent behavior. This draft does not standardize proof transport, signatures, a live HTTP interface or a production identity provider.
