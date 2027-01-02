# R4: detect a change in deployed meaning

**Observation reviewer 0.1-draft.1.** [R4](../README.md#behavior-checks-with-independent-observations)
checks [semantic release](../../spec/core.md#cp-02-semantic-release) at approval
and before claim. The display name, source revision and numeric count can all
stay the same while the filter or resolved dependency changes. A forecast is
not an observation of what ran.

## Local rehearsal

Use Python 3.12 with SQLite from the repository root. Follow the
[file reader setup](../python/README.md) once, including its offline installation
option. Preserve the original LF bytes of the schema and [F2](../../examples/revoked-before-delivery.json).
With that environment active:

```sh
python -I -B conformance/behavior/exercise_deployment.py r4-local
```

Use the printed series identifier in place of `SERIES`:

```sh
python -I -B conformance/behavior/deployment.py SERIES r4-local
python -I -B conformance/behavior/test_deployment.py
```

The exercise uses a new output directory and a new in-memory SQLite database
for each control. The final probe and claim share one write transaction.
The synthetic count reads filter and upstream revision in the same statement
that records job metadata. The tests also switch the upstream revision after
both probes: two counts of one are not equivalent evidence. Discard incomplete
captures. The reviewer needs neither a database connection nor a Gateway.

## Controlled cases

Each directory contains one isolated request. These are alternatives, not a
sequence of attempts on a shared contract. R4 ends before delivery.

| Directory | Change relative to the reviewed basis | Decision and final observation | Claims / sends / jobs |
| --- | --- | --- | --- |
| unchanged | None | allow, RESULT_OBSERVED | 1 / 1 / 1 |
| early | Filter becomes settled before decision | review, REAPPROVAL_REQUIRED | 0 / 0 / 0 |
| late | Filter becomes settled after approval | allow, CLAIM_BLOCKED: MEANING_CHANGED | 0 / 0 / 0 |
| upstream | Only the resolved input becomes upstream-2 after approval | allow, CLAIM_BLOCKED: MEANING_CHANGED | 0 / 0 / 0 |
| rollback | Filter restored to paid, old authority retired | allow, CLAIM_BLOCKED: RETIRED | 0 / 0 / 0 |
| hold | Deployment explicitly unavailable at decision | hold, UNAVAILABLE | 0 / 0 / 0 |
| unavailable | Deployment explicitly unavailable at claim | allow, CLAIM_BLOCKED: UNAVAILABLE | 0 / 0 / 0 |
| fresh | New review and contract for settled | allow, RESULT_OBSERVED | 1 / 1 / 1 |

## Supply observations

Choose an ASCII series ID independently before collection (identifier syntax
below, at most 110 characters). Provide all eight directories under a trusted
local root using regular files only. Establish provenance and complete coverage
outside the bundle. Keep revisions, roles and observer assumptions with the
report. Never present the rehearsal's output as another system's evidence.

Each case contains `trace.json` in the [file binding](../../bindings/json.md)
plus seven observation files. F2 fixes the actor scope, request, decision
clock and approval basis, not permission. Keep its intent and omit all status
queries. Use the corresponding decision from the table. A non-allow decision
has no contract, contract reference or reports. A block has just the first
report with its event and reason replaced. Success has the first three reports.
Keep F2 receipt times, issuers and gap conventions. For `fresh` use sales-r2,
definition-2, review-2 and settled in the release and matching actions. Use
fresh-request, fresh-message, fresh-decision, fresh-contract and fresh-grant
instead of the corresponding after-prefixed values, including linked references.
The independently fixed resolved input is upstream-1 for both reviews.

Each `CHANNEL.json` has exactly four keys:

- `channel`: the name below.
- `pin`: only `runId` (`SERIES.CASE`, using the directory name), `tenantId`,
  `requestId`, `intentId`, `traceSha256` (lowercase SHA-256 of the exact
  case trace bytes) and `endAt` (7).
- `coveredThrough`: integer 0 to 7. All channels must cover steps 1 through 7.
- `records`: up to 64 rows, strictly increasing by integer `step`, from 1 to
  the covered step. Include explicit empty arrays. Steps are logical, not seconds.

M means the flat fields sourceId, sourceRevision, target, definitionRef, unit,
grain, zone, start, end, status, dependenciesRef and inputsRevision.

| Channel | Exact fields besides step | Observation |
| --- | --- | --- |
| reviewed | M, id, issuerId, reviewRef | 1: original review |
| probes | sourceId, probeId, outcome | 2: decision; 3: claim only if approved. Distinct IDs, observed or unavailable |
| actual | M, probeId | Same step and ID for each observed probe only |
| eligibility | requestId, contractId, authorityRef, releaseId, state, observationRef | 3 if approved: active except retired on rollback; first receipt reference |
| claims | requestId, contractId, claimId, observationRef | 4: actual consumption |
| sends | requestId, claimId, dispatchId, observationRef | 5: actual dispatch |
| jobs | M, dispatchId, backendRef, resultSourceRef, observationRef | 6: observed execution, not the plan |

Link claim to send and send to job. Match the three effects to their respective
receipt references. Use UTF-8 JSON, at most 1 MiB per file. For observation
files use no BOM, repeated keys, fractions, exponents or non-finite numbers.
All row values except step, and run IDs, must fully match
`[A-Za-z0-9][A-Za-z0-9._:-]{0,127}`.

## Results

Exit 0 requires eight `MATCHED` cases. Exit 1 indicates a contradiction or
insufficient evidence. A missing probe cannot stand in for explicit
unavailability. A bound effect on a blocked attempt is a contradiction even
when another observation is missing. Exit 2 means controls, dependencies or
trace checks prevented comparison. Inspect each case, not just the exit code.
Counts are null for unusable or short windows. The rollback control checks the
restored definition and retirement record, not the full deployment history.
No outcome establishes collector authenticity, actual production behavior,
fees, delivery, independent verification or certification.
