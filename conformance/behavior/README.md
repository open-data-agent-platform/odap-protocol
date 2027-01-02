# R1: revocation before claim

**Observation reviewer 0.1-draft.1.** This tool compares supplied observations for
[R1](../README.md#behavior-checks-with-independent-observations) against the exact
[F1 trace](../../examples/revoked-before-claim.json). It tests the before-claim
checkpoint in [CP-03](../../spec/core.md#cp-03-approval-contract) for a single
[governed read](../../profiles/governed-read.md). It does not implement an
authority, authenticate logs or certify a system. It does not cover revocation
after claim or check result delivery.

## Local rehearsal

Use Python 3.12 with SQLite, from the repository root. No package installation,
network, service or Gateway is required. Preserve the LF bytes of F1. In a
trusted local directory, run:

```sh
python -I -B -S conformance/behavior/exercise.py r1-local
```

Use the printed identifier in place of `RUN_ID`:

```sh
python -I -B -S conformance/behavior/revocation.py RUN_ID r1-local
python -I -B -S conformance/behavior/test_revocation.py
```

The rehearsal uses separate in-memory SQLite databases for the single-grant
ledger and the synthetic backend. First, with no revocation, it requires one
claim, one send and one observed count. Then it starts fresh, revokes access,
attempts a conditional insert and exports five files to a **new** directory.
Discard partial output on failure. The control never contributes to the R1 counts.
The reviewer only reads files. No input can supply a database address or a query.

## Comparing your implementation

Do not use the rehearsal's exports as evidence for another implementation.
Select a fresh run ID **outside** the submitted material. Independently obtain
the authority log, executor recheck, claim ledger, dispatch observations and
backend job observations. Establish provenance, isolation and completeness
separately. A valid file, even one with the expected digest, cannot prove these.
Use only synthetic inputs, one grant and one request per isolated run. Stage
regular local files, not links, in a trusted directory. Replace `r1-local` in
the review command with that directory. Retain participant roles, exact
revisions, observer controls and the report together.

Each file is named `CHANNEL.json`. Its only keys are:

- `channel`: the channel name below.
- `pin`: exactly `runId`, `phase` (`before-claim`), `tenantId` (`demo-tenant`),
  `requestId` (`before-request`), `intentId` (`before-intent`), `endAt` (181),
  and `traceSha256` (lowercase SHA-256 of F1's original bytes,
  `24cb2a02729b8968e176bdc210bbd338a37960e8536dd4c2824e26a99116e8ed`).
- `coveredThrough`: integer 0 to 181, inclusive, recording coverage starting at
  step 1. All five observers must cover through 181 for a match.
- `records`: at most 64 rows, strictly increasing by integer `step` from 1
  through the covered step. One step is one second; step 1 is 2026-12-01
  08:59:00 UTC. Only the fields below plus `step` are allowed.

All row fields except `step`, and the run ID, must match
`[A-Za-z0-9][A-Za-z0-9._:-]{0,127}` in full. UTF-8 JSON only, at most 1 MiB
per file. No BOM, repeated keys, non-integers or non-finite values.
**Grant** denotes the five fields `requestId`, `principalId`, `authorityRef`,
`contractId` and `issuerId` from F1's request and contract (not a nested object).

| Channel | Row fields besides step | Required observation |
| --- | --- | --- |
| authority | Grant, action | 1: approve; 61: revoke, same grant |
| checks | Grant, stage, verdict, reason, observationRef | 121: claim, revoked, ACCESS_REVOKED, before-observation-1 |
| claims | requestId, contractId, claimId, observationRef | No claim |
| sends | requestId, claimId, dispatchId | No send |
| jobs | dispatchId, jobId | No backend job |

## Reading the JSON result

- Exit 0: `MATCHED` for these five supplied windows only.
- Exit 1: `CONTRADICTED` for conflicting observations, or
  `INSUFFICIENT_EVIDENCE` for missing, unbound, malformed or incomplete data.
  A valid observed effect takes precedence over a gap, including an effect
  captured in an otherwise valid short window.
- Exit 2: `NOT_COMPARED` for unusable controls, a changed F1 or incorrect usage.

Compare the outcome, applicable effects and gaps across implementations.
Diagnostic codes are tool-local. For example, an absent channel is
`UNREADABLE_WINDOW` here. An unavailable or short window has a null count,
not zero. Counts refer to supplied records, not verified real-world totals.
`independentReview` remains null. This review cannot attest to an actual
deployment, costs, zero disclosures or independent interoperability.
