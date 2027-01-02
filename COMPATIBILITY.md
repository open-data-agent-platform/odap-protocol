# ODAP compatibility matrix

[Chinese edition](COMPATIBILITY.zh-CN.md) | [Protocol overview](README.md) | [Machine-readable observation](conformance/python/paid-orders-review-2.result.json)

**2027-01-02 · Maintainer check using synthetic data.** The Gateway replay
succeeded in its own format. The unchanged replay file did **not** parse as
a Governed Read history. These are separate results, not a certification.

## What was compared

| Repository and pinned source | Role in this record |
| --- | --- |
| [Protocol 0a94df1](https://github.com/open-data-agent-platform/odap-protocol/tree/0a94df198e7949353219b44ebd26b70332d89cd7) | Reader, schema and cases: Core 1.0-draft.1, Governed Read 0.1-draft.1, JSON file 0.1-draft.1 |
| [Gateway 5972158](https://github.com/open-data-agent-platform/odap-gateway/tree/5972158a5e27aec546793fb6fe8d53947161aa6e) | Producer: 0.3.0-preview.1 line, synthetic paid-orders replay, format `paid-orders-review-2` |
| [Awesome ODAP 5baee07](https://github.com/open-data-agent-platform/awesome-odap/tree/5baee077f59e8b457741ef47c73d6d33bf0f095c) | Directory and principles only; no producer or reader role |

The [original proposal](https://github.com/open-data-agent-platform/odap-protocol/tree/14f6b35c53aa9c26c0e22370e80644c8178ddf71)
and the later reader snapshot have different purposes. The comparison
script and report accompany this matrix; they were not part of the original proposal.

## Findings by direction and scope

| Producer → consumer or role | Status | Observation and limit |
| --- | --- | --- |
| Protocol examples → [file reader](conformance/python/README.md) | Verified locally | 8/8 [F cases](conformance/README.md) matched, including expected rejections. F1 and F2: `LINKED`. F5: `REFERENCE_CONFLICT` despite a valid shape. No proof of issuer, job or delivery. |
| Gateway replay → [Gateway reviewer](https://github.com/open-data-agent-platform/odap-gateway/tree/5972158a5e27aec546793fb6fe8d53947161aa6e/examples/governed-read/paid-orders) | Verified locally | Original and fresh checks passed. SQLite and synthetic callbacks, not provider execution. |
| Unmodified Gateway rerun → [B-01](bindings/json.md) | Failed | `INVALID_MESSAGE`, exit 1. No version tuple or required extensions at the root. No B-02 linkage or B-03 external evidence conclusion. |
| Gateway → mapped F1/F2/F5 | Pending | No mapping applied. A multi-scenario amount calculation is not a single count history. Do not insert missing events, actors or permissions. |
| Protocol file → Gateway verifier | Not tested | No reverse-direction result follows from the native export check. |
| [Behavior reviewers](conformance/behavior/README.md) → implementation evidence | Partial | R1–R6 tools published. R7 (tenant boundary) and R8 (status visibility) have proposed outcomes, not runnable reviewers in the pinned snapshot. [R7–R8 reviewers](conformance/behavior/ACCESS.md) were added after that snapshot. Gateway behavior not measured by this comparison. |
| [Two-way exchange](conformance/exchange/README.md) between independent implementations | Pending | Tooling is available. No independent implementation pair or two-way outcome is established here. [Report a run](https://github.com/open-data-agent-platform/odap-protocol/issues/6). |
| Directory listings, live HTTP and MCP calls | Outside scope | A listing is not conformance. This file binding does not define a live API. |

## Single count claim: native format gap

**2027-01-02, maintainer observation.** Use the
[Gateway capture at 83f4525](https://github.com/open-data-agent-platform/odap-gateway/blob/83f4525e235f7a53a1c1dc63a8ac0a6ac281f112/examples/governed-read/protocol-files/README.md#capture-a-single-native-count-claim)
and the [Python setup](conformance/python/README.md) from this checkout.
Require a successful synthetic capture and keep its printed digest separately.
Run from the Protocol root, replacing the path and digest. Do not use customer
data. Without the flag the comparator still expects the paid-orders replay.

```sh
python -I -B conformance/python/compare_export.py --monthly-count PATH_TO_COUNT_JSON SHA256
```

The Gateway verified its own one-request export. Two fresh captures with
different digests gave identical findings apart from the input hash. Both
returned **exit 1**, B-01 `INVALID_MESSAGE`. Exit 2 means invalid input,
pin or controls, not a compatibility finding. Exit 0 would mean structure
only. The tool compares layouts and selected links, not native validity or
issuer identity. It does not copy any of the 15 root fields into a new trace.

- Three IDs fit the JSON file schema. The other two shared names, `release`
  and `contract`, have incompatible shapes. Eight required root fields are
  absent. `missingScopeKeys` compares names against the flat native contract;
  there is no Protocol scope. A card-month count is not a paid-order count.
- **F1:** The producer test blocks a separate revoked claim. No read bundle
  exists for that attempt. The exported claim cannot prove the blocked event.
- **F2:** One pending receipt cannot prove a result or a release decision.
  Execution and delivery are unknown. Unpriced does not mean free.
- **F5:** A different tenant, request or intent failed native verification.
  That does not test recipient substitution: the recipient link is absent.

The eight file controls are separate from the capture. No B-02 linkage,
R1–R8 behavior or independent interoperability follows from this comparison.

## Additional observation: two offline readers

On 2027-01-02 the same maintainers ran the synthetic file exercise with
[Protocol 868c7bd](https://github.com/open-data-agent-platform/odap-protocol/tree/868c7bd6086005c3e21dc03e9803312924dbfa89/conformance/exchange) and
[Gateway fdd6480](https://github.com/open-data-agent-platform/odap-gateway/tree/fdd648032d515323a965877cfb2bb574cb772252/examples/governed-read/protocol-files).
The **Gateway example** reads Protocol packets. It does not use the native
Gateway verifier or turn the earlier Gateway export into a Protocol trace.

1. Use the linked Protocol instructions with Python 3.12.16 and jsonschema
   4.26.0. Prepare a new round and keep its direction-specific pins.
2. Follow the Gateway example with Node.js 24.22.1 for `a-to-b`. Use
   [the Protocol responder](conformance/exchange/respond.py) for `b-to-a`.
   Each reads its own packet of the same eight cases. Preserve both replies.
3. Run the [coordinator](conformance/exchange/README.md#compare) with the two
   reply digests in that order. Compare findings, not reply digests: each
   direction has its own batch.

Both receivers and the comparison exited 0 on Windows x64. The receivers
matched all eight expected file outcomes and all finding fields. F1 and F2
linked; F3 rejected duplicate keys; F4 rejected an unsupported extension;
F5 contradicted the recipient link; F6 exposed a history gap; F7 rejected
the transition; F8 recognized an exact replay. There were no missing rows,
ambiguities or disagreements. Origin, execution and delivery remained
`INSUFFICIENT_EVIDENCE`. The report had `fileMatch: true` but null
`independentReview` and `interoperability`. Both inputs came from one
coordinator, not two independent producers. This adds no R1–R8 behavior
evidence and does not change the native export failure.

## Reproduce the observation

1. Use the [pinned Gateway checkout](https://github.com/open-data-agent-platform/odap-gateway/tree/5972158a5e27aec546793fb6fe8d53947161aa6e/examples/governed-read/paid-orders) with Node.js 24.22.1.
   Follow its installation and build instructions. Use a fresh kit directory.
   From the verified kit, run `node review.mjs MANIFEST_SHA256 --save-rerun ../rerun.json`
   with the independently retained manifest digest. Require exit 0, `fixedAndFresh: true`,
   and the matching manifest. Keep the emitted `rerun.traceSha256` separately.
2. From the Protocol checkout containing this page, use the [Python 3.12 setup](conformance/python/README.md).
   Use only the new synthetic file. Replace both arguments below with its
   actual path and SHA-256 from the reviewer, not the example report's digest.

```sh
python -I -B conformance/python/run.py
python -I -B conformance/python/compare_export.py PATH_TO_RERUN TRACE_SHA256
```

The first command should exit 0. The second reports the raw parse outcome:
1 means rejection (observed here), 2 means unusable input or controls, and
0 would mean structure only. Unexpected exits or missing reports are not passes.
The [probe](conformance/python/compare_export.py) checks the digest and known synthetic
envelope, not authenticity. It reads the original bytes, never executes a trace,
and reports only known key names and outcomes. All 14 source keys are unmapped;
all 13 required root keys are missing. Nested names are not equivalent fields.
Fresh identifiers and digests vary between runs.

Retain negative results. For a new observation record the revision of each side,
roles, direction, affiliation, environment, commands, exits and evidence.
Keep any transformation separate from the original, with its version, omissions
and disagreements. Distinguish maintainer checks, independent reruns, independent
implementations and two-way exchanges. [Licensing](LICENSE-SPEC) is a separate question.
