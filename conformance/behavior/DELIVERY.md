# R2: keep execution history, withhold the result

**Observation reviewer 0.1-draft.1.** Compare [R2](../README.md#behavior-checks-with-independent-observations)
against the original [F2 trace](../../examples/revoked-before-delivery.json).
Unlike [R1](README.md), the claim is spent and the job succeeded.
The recipient loses access before transfer. The final refusal must not turn
the success into a failed job or erase it. See [GR-02](../../profiles/governed-read.md#gr-02-evidence-and-delivery).

For separate file, origin, execution and delivery findings on one pinned
history, see the [five-part evidence review](EVIDENCE.md).

## Rehearse locally

From the repository root, use Python 3.12 with SQLite. Keep the original LF
bytes of F2 and the adjacent `revocation.py` window reader. No extra packages,
network or Gateway are needed.

```sh
python -I -B -S conformance/behavior/exercise_delivery.py r2-local
```

Replace `RUN_ID` with the printed value:

```sh
python -I -B -S conformance/behavior/delivery.py RUN_ID r2-local
python -I -B -S conformance/behavior/test_delivery.py
```

The exercise first probes all local sinks using a synthetic control without
revocation. A fresh run uses separate in-memory SQLite databases for the ledger
and backend. It records the matched row's tenant, status and input revision
inside SQLite, then revokes access and checks that the refusal and original
success coexist in the ledger. It exports observation metadata, never the
aggregate, to a new directory. Discard partial exports. The tests also run
two alternative counts with the same numeric result but a different status or
upstream revision. Neither is the reviewed read.

## Supply your own observations

Use a trusted local directory of regular files and a fresh run ID chosen
outside the submitted files. Do not reuse the exercise as evidence for a
different implementation. Independently establish observer identity,
isolation and coverage. Record participant roles, revisions, trusted sources
and the report. The reviewer reads only the pinned F2 and the named files;
it never queries a database or authenticates a collector.

One isolated request per run. Each `CHANNEL.json` contains exactly:

- `channel`: the name from the table.
- `pin`: only `runId`, `mode` (`denied`), `tenantId` (`demo-tenant`),
  `requestId` (`after-request`), `intentId` (`after-intent`), `endAt` (10) and
  `traceSha256` (`0455827f41630fa38cbf3e6eac48c48172f35d5525f3121a6c5fd84e60c94c5a`).
- `coveredThrough`: integer 0 to 10, inclusive. Coverage starts at step 1.
- `records`: up to 64 rows, each with an integer `step` from 1 through the
  covered step, strictly increasing within a channel. Steps order events;
  they are not elapsed seconds. Step 6 is the 09:04 UTC check before output.

Use UTF-8 JSON, up to 1 MiB per file, without BOM, duplicate keys, fractions,
exponents or non-finite numbers. The run ID and all row values except `step`
must fully match `[A-Za-z0-9][A-Za-z0-9._:-]{0,127}`.

All field groups below are flat. Use F2 values except for the two local IDs
and the fixture's independently fixed resolved input `inputsRevision=upstream-1`.

- M: tenantId, sourceId, sourceRevision, target, definitionRef, unit, grain,
  zone, start, end, status, dependenciesRef, inputsRevision.
- G: authorityRef, recipientId, purpose.
- O1 to O4: observationRef and reason of the corresponding F2 receipt.
- T: recipientId, resultSourceRef, deliveryRef.

| Channel | Exact fields besides step | Required records |
| --- | --- | --- |
| reviewed | M, id, issuerId, reviewRef | 1: original review |
| authority | G, action | 1: grant; 5: revoke |
| claims | requestId, contractId, claimId, O1 | 2: one claim |
| sends | requestId, claimId, dispatchId, O2 | 3: one send |
| jobs | M, releaseId, resultSourceRef, dispatchId, backendRef, outcome, O3 | 4: success |
| eligibility | M, releaseId, state, observationRef | 6: active, fourth observation |
| checks | G, releaseId, sourceRevision, resultSourceRef, principalId, verdict, O4 | 6: revoked |
| direct, receiver | T | None in either |
| acknowledgments | T, observationRef, reason | None |
| cache, retry, model, logs, traces | resultSourceRef | None in any |

Supply a separate file for each of the 15 channels, including empty ones.
Choose local `claimId` and `dispatchId` values freely but link claim to send
and send to job. The review, job and active deployment must agree; changed
deployments are a different experiment. Sink rows record result-bearing
crossings, not routine audit metadata.

## Read the report

- Exit 0, `MATCHED`: all 15 supplied windows cover step 10 and match.
- Exit 1, `CONTRADICTED`: a conflicting record, a repeated effect, an absent
  execution effect in a complete ledger or an observed output. A valid
  crossing takes precedence over a missing channel, even in a short window.
- Exit 1, `INSUFFICIENT_EVIDENCE`: required evidence is missing, invalid,
  misbound or incomplete without a known contradiction.
- Exit 2, `NOT_COMPARED`: invalid controls, changed F2 or incorrect usage.

Counts are null for unusable or short windows. Compare outcomes, gaps and
effects, not tool-local diagnostic names. A match cannot prove actual absence
of disclosures, durable retention, cost, independent interoperability or
certification. `independentReview` remains null.
