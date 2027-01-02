# Two contracts sharing one read budget

**Optional exercise 0.1-draft.1, not a new protocol requirement.** [R3](CONTENTION.md)
tests two contenders for one contract. Here two different requests each have
a valid single-use contract. Can both spend the last slot? Can a stopped
dispatch recover its debit? This probes [attempt accounting](../../profiles/governed-read.md#gr-03-accounting-and-inspection)
and [current checks](../../spec/core.md#cp-04-enforcement). The shared pool,
specific limits, synthetic IDs and observation format are exercise controls,
not a wire binding or a change to R3.

## Try it offline

From the repository root, use Python 3.12 with SQLite. Keep the sibling
`revocation.py` window reader. No dependencies, Gateway or existing database
are needed. Use a new directory each time and replace RUN_ID with the ID
printed by the first command. Keep it separately from the submitted windows.

```sh
python -I -B -S conformance/behavior/exercise_attempts.py one captured-one
python -I -B -S conformance/behavior/attempts.py RUN_ID one captured-one
python -I -B -S conformance/behavior/test_attempts.py
```

Two threads finish their grant checks on separate connections before a barrier
sets the shared ceiling. SQLite serializes the two claim decisions. A second
in-memory database records jobs for a synthetic count of paid orders for
`demo-tenant` in [10,20). The control store is closed and reopened before
dispatch and again before retry. No result rows are exported.

| Mode | Claim ceiling | Prior unresolved hold | Dispatch ceiling | Claims / debits / sends / jobs |
| --- | ---: | ---: | ---: | --- |
| one | 1 | 0 | 1 | 1 / 1 / 1 / 1 |
| two | 2 | 0 | 2 | 2 / 2 / 2 / 2 |
| zero | 0 | 0 | 0 | 0 / 0 / 0 / 0 |
| unknown | unknown | 0 | unknown | 0 / 0 / 0 / 0 |
| held | 1 | 1 | 1 | 0 / 0 / 0 / 0 |
| stop | 1 | 0 | 0 | 1 / 1 / 0 / 0 |

The initial ceiling is two. Each confirmed claim consumes one read attempt;
a blocked claim consumes none. The unresolved hold belongs to an earlier attempt,
not to either contender. It persists even after recovery. In all modes the
ceiling rises to four before replaying both original attempts. No fresh
approval is given. Neither a blocked attempt nor a spent grant can restart.

## Supply your own observations

Run just the second command with your own capture. Use eight UTF-8 JSON files
named `CHANNEL.json`, including empty channels. For example, a complete
job window for the stop case:

```json
{"pin":{"version":"attempt-pool:0.1-draft.1","runId":"demo-42","mode":"stop","tenantId":"demo-tenant","poolId":"shared-reads","unit":"read-attempt","endAt":12},"channel":"jobs","coveredThrough":12,"records":[]}
```

Use the same pin everywhere, changing only runId and mode for the run.
Each record has one integer `step` and exactly the string fields below.
Use logical slots, not timestamps. Steps increase strictly within a file,
from 1 through the integer coveredThrough (0 to 12). Each file is limited
to 1 MiB and 64 records. No duplicate keys. Run ID and record strings must
match `[A-Za-z0-9][A-Za-z0-9._:-]{0,127}`.

| Channel | Slots | Fields and values |
| --- | --- | --- |
| starts | 1, 2 | contractId S (`left`, then `right`), requestId `request-S`, intentId `intent-S`, remaining `1` per grant |
| limits | 3, 6, 9, 12 | ceiling at claim, dispatch, recovery and end; held as above; spent is `0` initially then the confirmed claim count, excluding held |
| claims | 4, 5 | contractId S, claimId `claim-S` for each admitted side |
| blocks | 4, 5 | contractId S for each refused side |
| debits | same as claims | contractId S, claimId `claim-S`, unit `read-attempt` retained after retries |
| sends | claim slot + 3 | contractId S, claimId `claim-S`, dispatchId `send-S` if sent |
| jobs | same as sends | dispatchId `send-S`, sourceId `orders`, releaseId `sales-r1` |
| retries | 10, 11 | contractId S (`left`, then `right`), outcome `blocked` |

Replace S with the side throughout. Assign slots 4 and 5 in actual serialized
decision order, one decision per side. The first takes priority if only one
slot is available. Normalize IDs consistently, keeping original evidence
separately. Both orders are valid but a single order must fit all channels.

## Interpret the result

`MATCHED` (exit 0) requires all complete windows and the exact history.
`CONTRADICTED` (1) includes observations that cannot coexist in one order,
even when another channel is missing. Otherwise gaps yield
`INSUFFICIENT_EVIDENCE` (1). Incomplete counts are null, never zero;
short windows can demonstrate an effect but not its absence. Invalid run ID
or mode gives `NOT_COMPARED` (2); wrong argument count also exits 2.
The comparison does not authenticate the producer or prove capture completeness,
production concurrency safety, independent review, provider billing or result
delivery. Monetary cost is unknown. Keep this separate from the F1-F8 and
R1-R8 reports.
