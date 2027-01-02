# Implement a file verifier · 0.1-draft.1

[Chinese edition](IMPLEMENT.zh-CN.md)

Your role is **verifier** for one direction of a synthetic review. Implement
the reader yourself, in any language, from these documents. No Gateway,
account, network, coordinator program or supplied reader is needed.
Do not dispatch work, disclose data, resolve remote references or infer
permission from the control. This is a draft exercise, not certification.

## Before opening the cases

1. Agree on the source revision and receive the direction, run, batch,
   controlSha256 and indexSha256 through a trusted channel independent of
   the kit. Obtain the control file separately. Use lowercase SHA-256 over
   exact bytes. A digest by itself does not authenticate anyone.
2. Match INDEX.json against indexSha256 **before** trusting the index.
   Require format `odap-verifier-kit:0.1-draft.1` and the agreed four other
   values. Its `files` table lists every other file by relative path and
   digest. Compare to the actual tree, including hidden files. Accept only
   ordinary directories and single-link files. Do not follow links or use
   untrusted paths. Stop on missing, extra or changed material.
3. Match the control and packet/manifest.json against controlSha256 and
   batch respectively. Check run and direction in both, batch and the
   trace schema digest in the control. Check manifest format
   `odap-file-exercise:0.1-draft.1`, Core 1.0-draft.1, Governed Read
   and JSON file 0.1-draft.1. Require eight ordered input IDs F1 through
   F8, their original file digests and corresponding control scopes. Only
   F8 has a non-null prior: F1, with identical input bytes and scope.
   Reject ambiguous envelopes, including repeated keys. A malformed trace
   inside an intact packet is a case to evaluate, not a packaging error.

## Review and return

Read spec/core.md, profiles/governed-read.md and bindings/json.md in order.
The profile's comparison table link is deliberately outside the kit.
Use schemas/read-trace.schema.json locally. Evaluate the original bytes
under that case's synthetic inspection scope. Start fresh each time except
for F8: attempt it only after accepting F1 in this direction and run
(`LINKED`, structure and localLinks both `VERIFIED`).

Return a single UTF-8 JSON object matching reply.schema.json, at most
1 MiB, without BOM, duplicate members or extra fields. Copy `batch`.
For each attempted case, copy its manifest entry (id, sha256, prior)
into `rows` once in input order and add `result`:

- Use CP-08 precedence for the first applicable file error in `status`;
  use `LINKED` for completed local checks without error.
- For CP-07, assess `structure` (B-01 syntax and schema) separately from
  `localLinks` (B-02 identities, scope and history). A demonstrated conflict
  contradicts a check. A missing prefix leaves links unresolved. An illegal
  transition does not undo a successful link check. Unsupported formats
  stop before schema judgment. Use `INSUFFICIENT_EVIDENCE` for unestablished
  findings, including checks not reached.
- Assess `origin`, `execution` and `delivery` separately. No independent
  records of these are supplied. A reported denial does not prove zero
  operations. Retain your reasoning separately; never guess missing rows.

Set `ambiguity` to null or give the first disputed case ID, clause and
digest of a separate redacted note per the reply schema. Keep the kit
unchanged. Send only the reply and convey its digest separately.

Record your implementation revision, role, environment, steps, source
materials, shared logic, affiliations, limitations and original evidence
references separately. Agree on permission before sharing any attribution
or evidence. A rerun, an independent implementation and a two-way exchange
are different claims; matching files alone establishes none of the latter two.

Source: [ODAP Protocol contributors](https://github.com/open-data-agent-platform/odap-protocol).
See LICENSE-SPEC and LICENSE in the kit.
