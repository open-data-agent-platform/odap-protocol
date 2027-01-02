# Receiver intake and return checks · draft

[Chinese edition](README.zh-CN.md) · [Exercise instructions](../README.md)

Check one direction of `odap-file-exercise:0.1-draft.1` offline using
[check.py](check.py) and the Python 3.12 standard library. The single file
does not use the coordinator, a reference reader or the other receiver.

## Before reviewing

Obtain the direction, run ID, manifest digest (`batch`) and control digest
(`controlSha256`) through a trusted channel separate from the packet. Stop
if unavailable. Never derive the expected values from the files under test.
Digests do not identify senders or authorize access.

Work in a stationary local directory with ordinary single-link files. Put
the nine inputs in `packet`. Keep the separate control, the published
[trace schema](../../../schemas/read-trace.schema.json) and checker outside it.
Receiver B substitutes the trusted values for the last three arguments:

```sh
python -I -B -S check.py packet control.json read-trace.schema.json a-to-b RUN BATCH CONTROL_SHA256
```

Receiver A uses `b-to-a` and the corresponding trusted values. The checker
verifies bytes, versions, direction, ordered case identities and scope
envelopes. It never parses the eight traces, including the intentionally
malformed input. F8 must point to F1 with identical bytes and scope.
Use your own implementation for the actual judgments.

## Before returning

Keep your reply and the published [reply schema](../reply.schema.json)
outside the packet too. Repeat intake with two extra paths:

```sh
python -I -B -S check.py packet control.json read-trace.schema.json a-to-b RUN BATCH CONTROL_SHA256 --reply reply.json reply.schema.json
```

This checks the vocabulary, case hashes and replay prerequisites. Only
the vocabulary file tolerates checkout line-ending conversion. Retain the
exact reply and convey its reported `replySha256` separately. Never submit
the checker report instead of the reply.

| Exit | Status | Interpretation |
| --- | --- | --- |
| 0 | FILES_MATCH | Intake matched, no reply checked. |
| 0 | ROWS_PRESENT | All rows present with no reported ambiguity. Every finding could still be wrong. |
| 1 | FOLLOW_UP | Missing cases or open ambiguity. Preserve the partial result. |
| 2 | INPUT_REJECTED or REPLY_REJECTED | Stop and check those materials. Invalid command syntax also exits 2. |

`findingsChecked` is always false. The coordinator compares the findings.
Neither step proves independence, execution, delivery, interoperability or certification.
