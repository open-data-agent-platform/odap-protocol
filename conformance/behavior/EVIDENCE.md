# F2 evidence review: one history, five findings

[Chinese edition](EVIDENCE.zh-CN.md) | [R2 windows](DELIVERY.md) | [File checks](../python/README.md)

**Optional review tool `f2-evidence-review:0.1-draft.1`.** This exercise
addresses [the evidence question](https://github.com/open-data-agent-platform/odap-protocol/issues/5)
for [CP-07](../../spec/core.md#cp-07-evidence-receipt) and
[B-03](../../bindings/json.md#b-03-trust-and-limits). It does not change the
draft binding. The fixed [F2 file](../../examples/revoked-before-delivery.json)
records successful execution followed by refusal to release the result.
Changing the evidence supplied for review must not change those bytes.

The optional [archive signer review](../origin/README.md) examines separate
statements about F1 and F2, not the R2 observations used below.

## Reproduce

Use the [Python 3.12 environment](../python/README.md) with SQLite and
jsonschema. From the repository root, choose a new directory. No account,
Gateway or live backend is required. Only the first command creates the
synthetic R2 run. Preserve its printed run ID and index digest separately.

```sh
python -I -B conformance/behavior/evidence.py exercise observations
python -I -B conformance/behavior/evidence.py RUN_ID observations observations/index.json INDEX_SHA256
python -I -B conformance/behavior/test_evidence.py -v
```

Discard partial output on failure. The second command only reviews files.
The tests change evidence in disposable copies, not the published history.
Examples of expected **comparisons** for the same file:

| Observation set | Execution | Delivery |
| --- | --- | --- |
| Complete local rehearsal | Matched | Matched refusal |
| Missing job window | Insufficient | Matched refusal |
| Complete job window explicitly empty | Contradicted | Matched refusal |
| Different observed upstream revision | Contradicted | Matched refusal |
| Missing claim and receiver, but a short trace window shows output | Insufficient | Contradicted |

## Reviewer inputs

Use stationary, trusted local directories and sanitized synthetic records
only. Choose the run ID and obtain the index SHA-256 outside the submission.
For another capture the reviewer must retain the original window hashes
independently. Do not hash a replacement and treat that as provenance.

Supply the exact [R2 windows](DELIVERY.md#supply-your-own-observations).
The separate index is a UTF-8 JSON object (at most 1 MiB, no duplicate keys)
with exactly these fields:

- `version`: `f2-evidence-review:0.1-draft.1`.
- `runId`: the independently selected R2 identifier.
- `traceSha256`: SHA-256 of the original LF bytes of F2, pinned by both readers.
- `windows`: exactly the 15 R2 channel names, without file extensions. Each
  value is the SHA-256 of the exact original file, or null for an unavailable
  pin. All digests are 64 lowercase hexadecimal characters.

The reviewer reads only the named inputs, never URLs from records. It stages
checked bytes in a private temporary directory for the R2 reader. A missing
pin, changed bytes, wrong round or incomplete coverage is a gap, never a
measured zero. A bound output observed during partial coverage still counts
against withholding. A digest identifies bytes, not an issuer.

## Interpret the report

- `structure` and `localLinks` concern only B-01 and the local part of B-02.
  The tool stops if the published file or schema changed or local checks fail.
- `origin` remains `INSUFFICIENT_EVIDENCE`: no issuer authentication.
- `execution` compares the review, claim, send and original job windows.
- `delivery` compares grant and revocation, release eligibility, recipient
  checks and all eight output windows. A matching refusal is not a delivery
  acknowledgment and does not establish that the job ran.

For the last two dimensions, `comparison` is limited to supplied windows.
Conflicts take priority over gaps, retaining both. The `finding` can show
a contradiction against those records, but a match cannot upgrade actual
execution or delivery to verified. Independently establish source identity,
authority, execution identity, isolation and coverage before relying on such
claims. There is no combined conformance verdict.

Review exits: 0 both comparisons matched; 1 conflict or gap; 2 not compared
(check controls, files, dependencies or usage). A missing report is not a pass.
No result authorizes a read or disclosure, or attests independent review.
