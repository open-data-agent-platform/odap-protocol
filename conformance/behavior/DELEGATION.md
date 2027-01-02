# Two-hop delegation at one checkpoint

[Chinese edition](DELEGATION.zh-CN.md) | [Core](../../spec/core.md) | [Governed Read](../../profiles/governed-read.md) | [Delegation discussion](https://github.com/open-data-agent-platform/odap-protocol/issues/7)

`delegation-review:0.1-draft.1` compares supplied synthetic observations
for CP-01 and CP-03. One grant per hop **and** the current policy must
each cover the entire requested tuple. A right for a different recipient
and another for a different purpose cannot be combined.

These are test controls, not protocol fields, a credential format or a
production authorization service. The [original F2](../../examples/revoked-before-delivery.json)
fixes the request, release and proposed contract terms. Its historical
decision and reports are **not** evidence of these fresh checks. Each
directory is a separate counterfactual, not a continuation or a retry.
Assume healthy enforcement and all unrelated prerequisites met, including
prior steps where applicable. No output here authorizes action.

## Reproduce

Use Python 3.12 with SQLite, original LF inputs and a new trusted local
directory. No network, package installation, Gateway or business data.
Run from the repository root. After the first command substitute the
printed `claim-changed` entry's runId and controlSha256 in the second.

```sh
python -I -B -S conformance/behavior/exercise_delegation.py checkpoints
python -I -B -S conformance/behavior/delegation.py RUN_ID claim CONTROL_SHA256 checkpoints/claim-changed
python -I -B -S conformance/behavior/test_delegation.py -v
```

The [capture](exercise_delegation.py) uses an in-memory SQL condition
to insert a synthetic effect marker. Only rights, revocation and validity
vary. No job, contract or result is sent. Repeat the second command with
each directory's own controls and stage. Every STAGE-active expects PASS
and one marker; STAGE-changed expects BLOCK and zero markers:

| Stage | Role ID | Marker | Change before recheck |
| --- | --- | --- | --- |
| issue | authority-a | ISSUED | Second hop splits purpose and recipient across two rights |
| claim | executor-a | CLAIMED | First hop revoked |
| dispatch | executor-a | DISPATCHED | Second hop expires exactly at the check |
| disclose | discloser-a | SENT | Current policy has no matching right |

A block here says only that this checkpoint cannot proceed. It does not
choose among deny, hold or review, restore a claim, erase earlier effects
or determine whether an unconfirmed transfer arrived.

## Compare another capture

Do not reuse a rehearsal as evidence for your implementation. Agree on
an isolated run, stage, trusted observation time and independently
obtained SHA-256 of the exact control bytes. Supply those three CLI
arguments (run ID, stage and lowercase digest) outside the directory.
Use ordinary stationary local files, UTF-8 JSON objects without BOM or
duplicate keys, at most 1 MiB each. Use the [R1](README.md) identifier
alphabet for run IDs and identifiers. Do not put credentials in the files.

**control.json** contains only version (this review format), runId, stage,
traceSha256 (original F2 bytes), at (UTC second as in F2), session, owner,
basis, first, second and policy. The six sources below can be null for a
missing observation, not an explicit denial. Use exact keys and types:

- session: request.scope fields plus tenantId and boolean verified. Check
  the actual authenticated actors, not a role or a copy of the request.
- owner: independently observed tenantId, sourceId, target and releaseId.
  This test excludes cross-tenant grants.
- basis: issuerId, authorityRef and policyRevision from current policy,
  compared to the proposed contract.
- first, second and policy: distinct id, fromId, toId, tenantId,
  delegationRef, boolean verified and revoked, validFrom, expiresAt and
  rights. Edges are analyst-a to broker-a, broker-a to agent-a and
  authority-a to agent-a respectively. For each grant and the contract
  use validFrom <= at < expiresAt.
- Each rights list holds up to 64 entries, each with the seven flat
  request.action fields plus audienceId, recipientId and sourceId.
  Compare all values exactly, including the two positive integer limits
  (at most 2147483647). A null list means unseen; an empty list grants
  nothing. Missing evidence never permits fallback to the caller.

**checks.json** and **effects.json** are separately observed [R1-style
windows](README.md) with only channel (filename stem), pin, coveredThrough
and records. Pin contains only version, runId, stage, controlSha256 and
endAt (3). Steps are local sequence positions, not timestamps. Rows bind
actorId from the table, requestId `after-request` and contractId
`after-contract` (the proposed ID even before issuance). Include only those
fields plus step and the channel-specific field:

- checks: step 1, verdict PASS or BLOCK.
- effects: step 2, effect from the table, or no rows when blocked.
  Cover both channels through step 3. A short window cannot prove zero;
  a visible forbidden action can still contradict the control.

## Interpret

[Review](delegation.py) exits 0 only for MATCHED. Exit 1 means CONTRADICTED
or INSUFFICIENT_EVIDENCE. Inspect gaps even on contradiction: a known
revocation is not canceled by a missing session. Exit 2 indicates invalid
invocation or unusable controls. Never turn unknown counts into zeros.
The checker does not authenticate sources, prove log completeness, verify
all business effects or certify an implementation. Record provenance,
versions, exclusions and reviewer independence separately.
