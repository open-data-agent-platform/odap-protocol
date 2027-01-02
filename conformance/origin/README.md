# Archive signer review for F1 and F2

[Chinese edition](README.zh-CN.md) | [Evidence findings](../behavior/EVIDENCE.md) | [Core CP-07](../../spec/core.md#cp-07-evidence-receipt)

**Optional exercise `archive-origin:0.1-draft.1`.** Check whether designated
signers attested to particular objects in the exact [F1](../../examples/revoked-before-claim.json)
or [F2](../../examples/revoked-before-delivery.json) archive. This is not a
signature requirement for the [JSON draft](../../bindings/json.md#b-03-trust-and-limits).
It covers neither the original issuance time nor the truth of the events.

## Reproduce

From the repository root with Node.js 24.22.1, preserve the LF bytes of both
examples. No packages, accounts, network or Gateway needed.

```sh
node conformance/origin/exercise.mjs
node --test conformance/origin/test.mjs
```

The exercise uses fresh in-memory keys per role and archive. It emits two JSON
lines with four and seven findings respectively. Require both lines and exit
0. Exit 1 means an unexpected finding, 2 an unavailable exercise. Do not
count a missing report as success. The synthetic signers and verifier are
maintainer tools, not independent implementations.

## Supply statements

Import `reviewOrigin(input, control, roster, statements)` from
[review.mjs](review.mjs). Use ordinary local data structures, not executable
objects from a submitter. This API accepts only the two fixed examples as
byte arrays. It checks the selected example digest before parsing. General
file checks remain [separate](../python/README.md).

1. The reviewer independently selects a context with exactly `caseId`
   (F1 or F2), `runId`, `snapshotId`, `tenantId`, `requestId`, `intentId`
   and `actors` (all six request scope fields). Use fresh run and snapshot
   identifiers matching `[A-Za-z0-9][A-Za-z0-9._:-]{0,127}`. The control is
   this context plus `mayInspect: true` from a current access check. Never
   trust inspection permission or identity supplied by the archive.
2. The reviewer supplies a trusted Map keyed by `kind:objectId`. Each entry
   has `binding` (the context plus `role`, `kind`, `objectId`), `issuerId`,
   `eligible: true` and `publicKey` (Node Ed25519 public KeyObject). Establish
   key ownership and eligibility outside this exercise. Use publisher for
   SemanticRelease, authority for AuthorizationDecision and ApprovalContract,
   reporter for each EvidenceReceipt. Use the decision's messageId and each
   other object's id. Reject duplicate slots before constructing either Map.
3. The statement Map uses the same slots. Each value is a 96-byte Uint8Array:
   32 raw bytes of the claimed SHA-256 of the **whole original archive**,
   followed by the 64-byte Ed25519 signature over the following UTF-8 JSON
   array. No whitespace, BOM, trailing newline or pre-hashing of the array.

Field order: version, caseId, runId, snapshotId, tenantId, requestId, intentId,
callerId, principalId, agentId, delegationRef, audienceId, recipientId, role,
kind, objectId, issuerId, lowercase hexadecimal archive digest. All are ASCII
strings. Exact signing input for one F1 publisher statement:

```json
["archive-origin:0.1-draft.1","F1","round-1","archive-1","demo-tenant","before-request","before-intent","client-a","analyst-a","agent-a","delegation-a","reader-a","team-a","publisher","SemanticRelease","sales-r1","publisher-a","24cb2a02729b8968e176bdc210bbd338a37960e8536dd4c2824e26a99116e8ed"]
```

## Read the findings

Wrong controls or archive bytes return `NOT_COMPARED` before roster lookup.
A missing, ineligible or unauthenticated statement yields
`INSUFFICIENT_EVIDENCE`. Only an authenticated statement under the selected
binding can contradict the recorded issuer or snapshot. A contradiction takes
priority over gaps without hiding the other objects. All expected statements
must verify for `VERIFIED` within `ARCHIVE_STATEMENTS_ONLY`.

This does not establish requester identity, observer authority, backend
execution, delivery or authentication of the separate R2 windows. Do not
replace the file reader's findings with this result. It grants no permission,
certification or independent review.
