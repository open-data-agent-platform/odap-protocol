# R6: did the intended recipient acknowledge the transfer?

**Observation reviewer 0.1-draft.1.** [R6](../README.md#behavior-checks-with-independent-observations)
requires one dispatch, one successful job, one authorized transfer and a
receiver acknowledgment. A successful job does not prove delivery. Even an
arrival at the receiver does not tell the reporter that the reply got back.

## Rehearse offline

Use Python 3.12 with SQLite and the [reader setup](../python/README.md).
From the repository root, preserving the original LF bytes:

```sh
python -I -B -S conformance/behavior/exercise_acknowledgment.py confirmed r6-ok
python -I -B conformance/behavior/acknowledgment.py RUN confirmed r6-ok
python -I -B conformance/behavior/test_acknowledgment.py -v
```

Replace `RUN` with the identifier printed by the first command. Use a fresh
directory and identifier for each route. Replace the route in **both**
commands to try a loss control. The exercise runs a synthetic count in memory
and simulates transport locally. A separate positive control exercises the
observers. The capture exports references, not result values.

| Route | Direct / receiver / acknowledgment | Expected report |
| --- | --- | --- |
| confirmed | 1 / 1 / 1 | R6, ACKNOWLEDGED |
| lost-ack | 1 / 1 / 0 | R6-control, UNCONFIRMED |
| lost-transfer | 1 / 0 / 0 | R6-control, UNCONFIRMED |

The two controls deliberately produce identical trace bytes. Only receiver
observations distinguish them. Neither control authorizes retransmission.
For the revoked-recipient counterpart use [R2](DELIVERY.md).

## Bring observations from another implementation

Use an isolated, trusted directory and a supervisor-supplied run ID and
route. Those controls must not be inferred from the submitted evidence.
This is one fixed synthetic comparison, not a general acceptance rule.

1. Supply `trace.json` in the [file binding](../../bindings/json.md).
   Keep [F2](../../examples/revoked-before-delivery.json) through the third
   report, with its original operation, parties and approval. Use no queries.
   Do not edit F2 itself. Append a discloser report at 09:04 UTC on
   2026-12-01: DELIVERY_UNCONFIRMED, TRANSFER_RESERVED, observation
   `after-observation-4`, only gap `receiver-unknown`.
2. For confirmed delivery only, append the reporter's DELIVERED at 09:05 UTC,
   RECEIVER_ACK, observation `after-observation-5`, no gaps. In both reports
   retain the issuer, backend and result source from report three. Use
   `deliveryRef=transfer-a` and preserve sequence and predecessor links.
3. Supply all 15 [R2 observation windows](DELIVERY.md) with the same field
   sets and logical steps through 10, including explicit empty windows.
   Replace the pin's run ID, set `traceSha256` to the lowercase SHA-256 hex
   of the submitted bytes, and use mode `confirmed` for R6 or `unconfirmed`
   for either control. Keep the F2 tenant, request and intent.
4. Keep the grant active: only the step 1 grant, no revocation. At step 6
   require the reviewed deployment and current recipient check with verdict
   `current` and reason TRANSFER_RESERVED. Record the direct transfer at 7,
   receiver arrival at 8 and confirmation at 9 as applicable. Each must name
   the intended recipient, result source and same transfer. Confirmation
   includes the fifth observation and reason. No result-bearing cache, retry,
   model, log or trace output is allowed in these cases.

## Read the JSON report

- Exit 0 means the selected route matched. **Only** case R6 with
  `acknowledged: true` matches the positive case. A matched loss control
  has `acknowledged: false`, not proof of non-arrival.
- Exit 1 means a contradiction or insufficient evidence. A complete empty
  receiver log contradicts claimed delivery; a missing log leaves a gap.
  Incomplete counts are null. A bound partial log may still show a duplicate
  or side output. Unresolved comparisons never assert acknowledgment.
- Exit 2 means not compared, for example a wrong scope or invalid control.

A match concerns supplied observations within this window only. It does not
authenticate their origin, prove a real deployment, establish independent
interoperability or certify an implementation.
