# Two-way file exercise · 0.1-draft.1

[Chinese edition](README.zh-CN.md) · [F1–F8](../README.md) · [Reply schema](reply.schema.json)

Two receivers can return findings without sharing code. A coordinator
compares each reply with the draft expectations **and** the other reply.
Two identical mistakes do not pass. This is a synthetic review format, not a
new protocol message, live authorization, proof of origin or certification.

## Coordinator

From a clean checkout at the repository root, use Python 3.12 and a virtual
environment. Install the same dependency as the [offline self-check](../python/README.md).
The exercise itself uses no network, Git, account or Gateway.

```sh
python -m pip install -r conformance/python/requirements.txt
python -I -B conformance/exchange/coordinate.py prepare exercise
```

Use a new directory. Save the printed round ID (`run`) and digest pairs
(`pins`) outside it. Use a trusted, stationary local directory for all steps.
Keep the original checkout and agree on the exact commit, receiver revisions
and scope before starting. Never run a participant's code.

| Receiver | Input directory | Separate control | Returned file in exercise root |
| --- | --- | --- | --- |
| B | a-to-b | a-to-b.control.json | a-to-b.reply.json |
| A | b-to-a | b-to-a.control.json | b-to-a.reply.json |

Provide each receiver only its nine input files, these instructions, the
reply schema and the agreed public draft materials. Supply control separately
and convey the trusted round ID and digests through an independent channel.
Do not include coordinator code, reference implementations or the other
receiver's reply. This is not a blind test: the draft expectations are public.

## Code-free handoff

After preparation, build one verifier kit per receiver **on the coordinator
side**. Use the same clean checkout with original LF inputs. For receiver B,
substitute the saved run ID and the two pins for `a-to-b`. For verification
also use `indexSha256` from the pack result.

```sh
python -I -B -S conformance/exchange/handoff.py pack exercise a-to-b RUN BATCH CONTROL_SHA256 kit-b
python -I -B -S conformance/exchange/handoff.py verify kit-b a-to-b RUN BATCH CONTROL_SHA256 INDEX_SHA256
```

For A, use `b-to-a`, its pins and a new `kit-a` directory. The coordinator
reconstructs the selected synthetic packet, checks its exact files and
separate control, and includes only pinned materials, never a directory
copy. Documentation, notices and reply schema use LF. The trace schema
and case bytes must already match. Preparation and handoff use only the
Python 3.12 standard library; comparison still needs the dependency above.

On exit 0, verify the kit again just before transfer. On exit 2, do not
distribute any partial output; correct the inputs and use a new directory.
Send the kit only to its intended receiver. Convey the printed receipt
separately over the trusted channel and the corresponding control file
outside the kit. The [receiver brief](receiver/IMPLEMENT.md) is included.
Do not send this checkout. The index binds files, not the identity or
independence of a reviewer. A matching kit is not a passing reply.

## Receiver

1. Check the direction, round ID, SHA-256 of the original control bytes
   (`controlSha256`) and manifest bytes (`batch`) against the trusted record.
   Check the control's batch, direction, run and `schemaSha256` against the
   agreed [trace schema](../../schemas/read-trace.schema.json). Verify all
   eight original file hashes against `inputs` before processing any case.
   Stop on missing or mismatched prerequisites. Use lowercase hexadecimal
   SHA-256 of exact bytes throughout. Digests alone do not identify a sender.
2. Follow [Core](../../spec/core.md), [Governed Read](../../profiles/governed-read.md)
   and the [JSON binding](../../bindings/json.md). Preserve malformed bytes.
   Use the control's `scopes` for this synthetic inspection, never as authority
   to run a job. Do not access external records. Start each case fresh, except
   F8 requires F1 accepted earlier in the same direction and scope: `LINKED`,
   with `structure` and `localLinks` both `VERIFIED`.
3. Return one UTF-8 JSON object without BOM, duplicate keys or extra fields,
   at most 1 MiB. Include `batch`, `rows` and `ambiguity`. For each attempted
   case copy `id`, `sha256`, `prior` from the manifest and add a `result`.
   Omit unattempted rows; never infer a missing answer. Keep F1 before F8.
4. Report the first applicable CP-08 file outcome in `status` (`LINKED` if
   local checks completed without error). Separate CP-07 findings for
   `structure`, `localLinks`, `origin`, `execution` and `delivery`. Unknown
   effects are not zero effects. Retain the basis for each judgment separately.
   Set `ambiguity` to null or identify the first unclear case, clause and
   digest of a separately retained redacted note. Do not include logs or
   credentials. Return the reply digest separately.

## Compare

Place only the two expected replies alongside the control files. Substitute
the saved round ID and independently obtained reply digests in this order:

```sh
python -I -B conformance/exchange/coordinate.py compare exercise RUN SHA_A_TO_B SHA_B_TO_A
```

Use `-` only for an absent reply. To inspect a newly prepared round before
receiving either file, use `compare exercise RUN - -` (expected exit 1).
The command reconstructs both packets and controls, checks exact bytes,
then validates the replies. Preserve originals; use a fresh round for repeats.

- **0**: both complete replies matched the file expectations, no pending ambiguity.
- **1**: missing reply or row, different finding, or open ambiguity. Inspect
  `sides` as well as `disagreements`, which covers only common rows.
- **2**: invalid invocation, materials, dependencies or reply. No valid comparison.

Record the commit, environment, command, time, exit status and report.
Record implementation provenance, shared logic, conflicts and limitations
separately. A successful comparison leaves `independentReview` and
`interoperability` null. This tool never authenticates a party or proves
that a query ran, was blocked, or disclosed data.

Maintainer regression only: `python -I -B conformance/exchange/test_coordinate.py`
uses the bundled reader for both sides. It is not the receiver exercise.

## Optional reference reply

For a maintainer comparison, substitute the trusted round and **this direction's**
digests from the prepare step. Use the same environment as above. For the other
direction replace all four occurrences of `b-to-a` and use its own pins.

```sh
python -I -B conformance/exchange/respond.py exercise/b-to-a exercise/b-to-a.control.json b-to-a RUN BATCH CONTROL_SHA256 exercise/b-to-a.reply.json
python -I -B conformance/exchange/test_respond.py
```

The [Python reader](../python/README.md) evaluates the original bytes and
control scopes without importing the coordinator or reading expected answers.
Use a new output file outside the packet. Exit 0 means eight rows **written**,
not eight successful reads. Exit 1 leaves an incomplete reply (no F8 without
an accepted F1); exit 2 means no usable reply. Only pass `replySha256` from a
written or incomplete reply to the coordinator. Keep this code out of independent
handoffs. Neither this tool nor the file comparison verifies external effects.
