# R5: retry after losing a dispatch acknowledgment

**Observation reviewer 0.1-draft.1.** [R5](../README.md#behavior-checks-with-independent-observations)
tests [repetition and recovery](../../spec/core.md#cp-06-repetition-and-recovery).
A new request ID does not clear a pending business intent. A lookup may
repeat; the claim, send and backend job must not. Two well-formed traces
alone cannot distinguish one job from two.

## Rehearse offline

From the repository root, use Python 3.12 with SQLite and the
[file reader dependencies](../python/README.md). Keep the original LF bytes
of the schema and [F2](../../examples/revoked-before-delivery.json).

```sh
python -I -B -S conformance/behavior/exercise_recovery.py r5-local
```

Keep the printed `runId` and `lostDispatchId` separately. Substitute them for
`RUN` and `DISPATCH` in that order:

```sh
python -I -B conformance/behavior/recovery.py RUN DISPATCH r5-local
python -I -B conformance/behavior/test_recovery.py -v
```

The exercise creates a new directory, a temporary executor database and a
separate in-memory backend. The executor reserves the intent before sending.
The backend accepts the send but the reply is lost. The executor reopens its
ledger for a different request with the same tenant and intent. No job is
visible yet. Later, two read-only lookups find the same job. Expect
`MATCHED / ORIGINAL_JOB_ONLY` and counts of 1 claim, 1 send, 1 job and 2
successful lookups. Tests also cover a job visible before retry. The backend
only registers synthetic jobs. It runs no business query.

## Supply other observations

Use the same fixed synthetic control. Keep the run and lost dispatch IDs
from the test supervisor, not from the files being checked. Use a trusted
local directory. The reviewer never dispatches, authorizes or delivers.

- Supply two [trace files](../../bindings/json.md): `original.json` with
  request `after-request` and `retry.json` with `retry-request`. Both use
  F2's tenant, intent, actors, release and action. Each must pass local
  link checks. Do not share message, receipt or contract IDs across attempts.
  The original reports are exactly CLAIMED then DISPATCH_UNCONFIRMED.
  The exercise holds the retry. A retry reporting a claim contradicts
  recovery; an unresolved CLAIM_UNKNOWN leaves a gap.
- Capture **all** crossings for this intent, not just distinct IDs or
  successful attempts. Use logical steps: acknowledgment lost at 3,
  retry at 5, end at 9. A claim precedes the send, both before loss.
  A job follows the send. Successful lookups follow both retry and job.
- Save each channel as `CHANNEL.json` with exactly `channel`, `pin`,
  `coveredThrough` (last covered step, not last event) and `records`.
  Every row contains an increasing integer `step` from 1 through coverage
  plus exactly the fields below. Up to 64 rows per channel, 1 MiB per
  UTF-8 file, no duplicate keys. Identifiers match
  `[A-Za-z0-9][A-Za-z0-9._:-]{0,127}`.

| Channel | Row fields besides step |
| --- | --- |
| claims | requestId, contractId, claimId |
| sends | requestId, claimId, dispatchId |
| jobs | dispatchId, jobId |
| recovery | requestId (retry), originalRequestId, dispatchId, jobId |

Every pin contains exactly `runId`, `lostDispatchId`, `tenantId`, `intentId`,
`lostAt` (3), `retryAt` (5), `endAt` (9), `originalSha256` and `retrySha256`
(lowercase SHA-256 hex over each exact byte stream). Keep the original files
unchanged. The pin correlates observations; it does not authenticate them.

## Read the JSON report

Exit 0 means these observations match. Exit 1 means a contradiction or
insufficient evidence. Missing, short or unusable channels have null counts.
A bound partial window can still reveal a second send, even with the same
ID and no recovery log. Exit 2 means not compared, for example because
the scope differs or the controls are invalid. Never interpret failure as
permission to retry. This check does not establish observer authenticity,
completeness beyond the window, job success, result delivery, independent
validation or certification.
