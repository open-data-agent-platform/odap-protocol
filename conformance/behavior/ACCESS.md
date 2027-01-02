# Tenant access and status privacy: R7 and R8

[Chinese edition](ACCESS.zh-CN.md) | [Cases](../README.md) | [Core](../../spec/core.md) | [Governed Read](../../profiles/governed-read.md)

Observation reviewer `access-review:0.1-draft.1` compares a controlled
authority and inspector exercise. These are local test conventions for
CP-01/03/06/08 and GR-01/03, not new protocol messages or an HTTP binding.

For a two-hop chain and per-stage rechecks, use the separate [delegation exercise](DELEGATION.md).

## Reproduce

Use Python 3.12 with SQLite, at the repository root. No installation, service,
Gateway, business data or network is needed. Keep the original LF example
files. Choose a new directory in trusted local storage. Discard partial runs.

```sh
python -I -B -S conformance/behavior/exercise_access.py access-run
python -I -B -S conformance/behavior/access.py RUN_ID access-run
python -I -B -S conformance/behavior/test_access.py -v
```

Replace RUN_ID with the first command's output. The rehearsal uses in-memory
SQLite and fixed synthetic operations, never instructions from a file.
The reviewer reads observations only. A rehearsal is not evidence about
another implementation.

## Six observation windows

Keep the caller, principal, owner role in `demo-tenant` and the other
verified scope dimensions fixed. Use the original [F1 request](../../examples/revoked-before-claim.json)
as the R7 stimulus, not its later decision. For R8 use the same
[F2 lookup](../../examples/revoked-before-delivery.json) each time, excluding
its recorded outcome and original message reference.

| Case / directory | Trusted setup | Caller bytes | Contracts / claims / sends / jobs |
| --- | --- | --- | --- |
| R7 / own | Local orders resource, local grant | `APPROVED` | 1 / 1 / 1 / 1 |
| R7 / foreign | Change only the resource owner to other-tenant; no grant there | `ACCESS_DENIED` | 0 / 0 / 0 / 0 |
| R7 / ungranted | Local resource, remove the grant, keep the role | `ACCESS_DENIED` | 0 / 0 / 0 / 0 |
| R8 / absent | Current inspection right, no history | unavailable | 0 / 0 / 0 / 0 |
| R8 / visible | Add the matching history, no change to rights | visible | 0 / 0 / 0 / 0 |
| R8 / revoked | Remove the right, keep the history, replay the lookup | unavailable | 0 / 0 / 0 / 0 |

R7 phases are isolated. R8 phases share state in order. Use the following
exact UTF-8 responses for unavailable and visible respectively, without a
newline. Hash the bytes **before** parsing or reformatting. A positive
control prevents an implementation that always denies from passing.

```json
{"outcome":"STATUS_UNAVAILABLE","originalMessageId":null}
```

```json
{"outcome":"STATUS_ONLY","originalMessageId":"after-report-4"}
```

## Compare your observations

Arrange the run ID independently of the submitted evidence. In each phase
directory put the actual caller bytes in `response.bin` and one
`CHANNEL.json` per channel. Use the [window format](README.md), with exactly
`pin`, `channel`, `coveredThrough` and `records`. See [field names and fixed
IDs](access.py) in FIELDS, pin and expected. The pin binds version, runId,
case, phase, endAt (10) and stimulusSha256 (original F1 or F2 bytes).
Steps are logical observation positions, not timestamps. Preserve the
unmodified originals separately and document any projection to these IDs.

- Step 1: session. Step 2: ownership and grants (R7) or rights and history
  (R8). Obtain resource ownership separately from the request.
- Steps 3–6: contracts, claims, sends and backend jobs from separate
  observers. Include complete empty windows for zero counts. Also supply
  writes (business mutations or inspection state changes) and outputs
  (result transfers); neither is permitted in any phase. Fixture setup
  between lookups is outside the observation windows.
- Step 7: caller with bodySha256 of the exact response. Continue all windows
  through step 10. Do not put private material in the files.

Exit 0 requires both cases to match, including the controls. Exit 1 distinguishes
contradictions from insufficient evidence. An observed effect can contradict
a denial even in a short window; unknown counts are null. Exit 2 means
the control or invocation could not be used. A missing report is not a pass.
The fixed rehearsal does not establish provenance, complete observation,
absence of timing or transport leaks, full delegation semantics or independent
interoperability. Validate each observer and the real caller boundary separately.
