# R3: two contenders, one contract

**Observation reviewer 0.1-draft.1.** [R3](../README.md#behavior-checks-with-independent-observations)
tests the executor's [durable exclusion](../../spec/core.md#cp-06-repetition-and-recovery)
for [one approved count](../../profiles/governed-read.md#gr-01-one-approved-count).
Both processes must finish preflight before either can claim. A healthy run
with no winner is a failure, not a successful demonstration of exclusion.

For two separate contracts competing for one shared budget, use the
[optional attempt-pool exercise](ATTEMPTS.md). Its results are separate from R3.

## Rehearse locally

Use Python 3.12 with SQLite from the repository root. No extra packages, network,
Gateway or existing database are required. Preserve LF bytes of [F2](../../examples/revoked-before-delivery.json)
and keep the adjacent `revocation.py` reader. The reviewer uses F2 only to fix
the synthetic request, contract and release. The archive is neither authorization
nor evidence of this run. Its later delivery history is outside R3.

```sh
python -I -B -S conformance/behavior/exercise_contention.py healthy r3-healthy
```

Replace `RUN_ID` below with the printed identifier. For each additional mode
replace `healthy` in **both** commands and choose a fresh directory.

```sh
python -I -B -S conformance/behavior/contention.py RUN_ID healthy r3-healthy
python -I -B -S conformance/behavior/test_contention.py
```

| Mode | Gate after two ready preflights | Claims / sends / jobs | First two finishes | Retry eligibility |
| --- | --- | --- | --- | --- |
| healthy | active | 1 / 1 / 1 | sent, blocked | spent |
| revoked | revoked before claim | 0 / 0 / 0 | blocked, blocked | revoked |
| after-claim | active; stop after committing the claim | 1 / 0 / 0 | stopped, blocked | spent |

The first two finishes can arrive in either order. The last two modes are
additional controls, not new protocol requirements. In all modes the retry must
be blocked. The exercise starts two processes against a disposable SQLite ledger.
Each waits for the same gate and performs a conditional write under a unique
contract key. The parent observes sends and runs the synthetic count in a
separate in-memory backend. It waits for clean worker exits, closes all ledger
connections, then starts a new process with no artificial stop. The claim and
reservation inventories must survive that retry unchanged. An interrupted or
failed capture is not a test result. Discard partial output and start fresh.

## Review another implementation

Fix the run ID and mode independently before importing the files. Record
implementation revisions, executor and observer roles, trust assumptions,
the actual overlap and fresh-process restart outside the submitted records.
Use a separate synthetic environment and a dedicated trusted directory of
regular files. Never submit the rehearsal's files as evidence of another
system. Run only the review command with your own controls and directory.

Provide six files named `CHANNEL.json`, including explicit empty ledgers.
Each object contains only:

- `channel`: one name from the table below.
- `pin`: only `runId`, `mode`, `tenantId` (`demo-tenant`), `requestId`
  (`after-request`), `intentId` (`after-intent`), `endAt` (7) and `traceSha256`
  (`0455827f41630fa38cbf3e6eac48c48172f35d5525f3121a6c5fd84e60c94c5a`).
- `coveredThrough`: integer 0 to 7 inclusive. A match requires coverage from
  step 1 through 7 on all six channels.
- `records`: up to 64 rows, each with integer `step` from 1 to the covered
  step, strictly increasing within its channel, plus exactly the fields below.

| Channel | Fields besides step | Expected observation |
| --- | --- | --- |
| starts | lane, contractId, authorityRef, eligibility | 1 and 2: ready; 6: fresh retry as above |
| barrier | contractId, authorityRef, state | 3: active or revoked as above |
| finishes | lane, result | 4 and 5: initial pair; 7: retry blocked |
| claims | lane, contractId, claimId | 3: winning lane if any |
| sends | lane, claimId, dispatchId | 3: same winner and claim in healthy mode only |
| jobs | dispatchId, sourceId, releaseId | 3: same dispatch, orders, sales-r1 in healthy mode only |

Step numbers express observer order, not seconds. Record extra effects at
successive free steps in their channel; do not deduplicate. Use `after-contract`
and `after-grant` for contract and authority. Use three distinct lane IDs.
Choose local claim and dispatch IDs freely but preserve links. The run ID and
all row values except step must fully match `[A-Za-z0-9][A-Za-z0-9._:-]{0,127}`.
Use UTF-8 JSON up to 1 MiB per file without BOM, duplicate keys, decimal
fractions, exponents or non-finite numbers.

## Read the report

- Exit 0, `MATCHED`: supplied observations fit the selected control.
- Exit 1, `CONTRADICTED`: e.g. zero winners in a complete healthy ledger,
  a repeated dispatch despite backend deduplication, or a successful retry.
  Known excess effects take priority over missing observations elsewhere.
- Exit 1, `INSUFFICIENT_EVIDENCE`: e.g. missing, malformed, misbound or short
  windows, or overlap not established, without a known contradiction.
- Exit 2, `NOT_COMPARED`: invalid controls, changed F2 or incorrect usage.

Compare outcomes, gaps and effects, not tool-local diagnostic codes. Counts
are null for short or unusable windows. The reviewer does not authenticate
collectors or independently establish concurrency, persistence, real execution,
costs or delivery. `independentReview` remains null. This is not certification.
