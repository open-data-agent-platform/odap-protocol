# HTTP status inspection · 0.1-draft.1

[Chinese edition](README.zh-CN.md) | [OpenAPI 3.1.0](openapi.json) | [Binding discussion](https://github.com/open-data-agent-platform/odap-protocol/issues/8) | [Recovery discussion](https://github.com/open-data-agent-platform/odap-protocol/issues/9)

**Optional proposal, not a deployed API.** Only the Inspector and the client
submitting a StatusQuery are in scope. A lost reply is a reason to look up
the original attempt, never to repeat a dispatch or a transfer. This proposal
applies to [Core 1.0-draft.1](../../spec/core.md) CP-01/05/06/08 and
[Governed Read 0.1-draft.1](../../profiles/governed-read.md) GR-03.
Requirements below apply only to this proposed binding.

## H-01 · Transport boundary

Use `POST /odap/status` over mutually authenticated HTTPS. The OpenAPI
server is a placeholder. Configure trust anchors and the intended audience
out of band. A failed transport authentication stops before inspection;
a client certificate alone grants no record access. No query string, path
identifiers, credentials in the body, content coding or redirects.
Bind the reply to this request through the HTTP exchange, not a shared cache.
Refuse an unexpected response or lost connection as unknown; do not infer
that a job is absent or a new attempt is safe.

## H-02 · Select the request

Require one `Content-Type: application/json` (case-insensitive media type,
no parameters) and at most 4,096 body bytes. Use one UTF-8 JSON object,
without BOM, unpaired surrogates, duplicate decoded keys or trailing data.
The closed request schema and identifier alphabet are in [openapi.json](openapi.json).
Match IDs exactly, not as URLs or normalized names. No type coercion.

```json
{
  "coreVersion": "1.0-draft.1",
  "profileVersion": "governed-read:0.1-draft.1",
  "bindingVersion": "http-status:0.1-draft.1",
  "requiredExtensions": [],
  "tenantId": "demo-tenant",
  "requestId": "after-request",
  "kind": "StatusQuery",
  "messageId": "after-lookup",
  "inReplyTo": "after-message",
  "intentId": "after-intent",
  "lookupRef": "after-inspection",
  "lostClaimAck": false,
  "stage": "delivery"
}
```

Here `inReplyTo` identifies the original AuthorizationRequest message,
not the request ID. `messageId` identifies the query. The client must keep
the original intent ID except when a lost claim acknowledgment prevents
recovery: only explicit null with `lostClaimAck: true` and `stage: "claim"`
can request the unique-match fallback. Never submit an outcome or report.

Check media type and coding (415), then size (413), then syntax and header
shape (400: three string versions and an array of required extensions are
mandatory). Reject any other version tuple or nonempty extension array
(422) before interpreting the rest. Reject other schema errors (400).
Return only `{"code":"INVALID_MESSAGE"}` for 400/413 or
`{"code":"UNSUPPORTED"}` for 415/422. Never consult a record to classify
those errors. This binding accepts no other protocol operation.

## H-03 · Fresh inspection

Before selecting a reply, including on retry, obtain a consistent trusted
view of the current caller, principal, delegation chain, agent, audience,
recipient, tenant, resource owner, policy, time and separate inspection
right. Never derive any of them from the body, a role or a past allow.
Resolve `lookupRef` only within that trusted scope. Require the same actor
scope, resource tenant and request. For a specified intent require that exact
intent. For a null intent require exactly one authorized attempt for the
request **before** checking its original message. Never use message IDs to
choose between ambiguous attempts. A foreign tenant is not a candidate.

Apply CP-06 within the verified tenant. A query ID already bound to a
different decoded request or another message kind is a conflict. Do not
replace the original. Keep the reason within the protected audit boundary;
return only the unavailable response. Identical retries may see a newer
verified prefix or lose access, without rewriting a past observation.
Never create a decision, claim, business write, job, receipt or delivery.
A missing current right, ambiguous history or unresolved evidence is not an
authorization to fall back to an older view.

## H-04 · Respond without revealing existence

Every application response uses `Content-Type: application/json` and
`Cache-Control: no-store`. No target-dependent headers, cookies, validators,
diagnostics or response metadata. For a supported valid query return 200
with just one of these forms, compact UTF-8 in the order shown, no newline:

```json
{"outcome":"STATUS_ONLY","originalMessageId":"after-report-4"}
```

```json
{"outcome":"STATUS_UNAVAILABLE","originalMessageId":null}
```

The first form references the latest verified report, or the decision if
there are no reports, only for a unique authorized match. It is not evidence
of execution, delivery or authorization. For all other lookups, including
absence, revocation, conflict and ambiguity, return the identical second
form. A transport or internal failure without a usable reply proves nothing.
Do not log bodies or include results in traces. Test infrastructure headers,
timing, logging and caching separately; the offline checks cannot cover them.

## H-05 · Archive boundary and reproduction

Keep the [file binding](../json.md) and this binding separate. For the
synthetic [F2 history](../../examples/revoked-before-delivery.json), retain
the original, select the query without its two reply fields, copy the outer
tenant and request ID and select the HTTP tuple. Do not copy the historical
answer, send the release or silently relabel the archive. The reverse mapping
is not lossless: a reply lacks the trusted history, observation point and
authority. Never create a history from an unavailable reply or overwrite an
earlier lookup with a newer tip.

From the repository root use Python 3.12 in an isolated environment with
the original LF example. The last two commands run offline.

```sh
python -m pip install -r conformance/python/requirements.txt
python -I -B conformance/http-status/exercise.py
python -I -B conformance/http-status/test_status.py -v
```

The [exercise](../../conformance/http-status/exercise.py) uses an in-process
[model](../../conformance/http-status/inspect_status.py) after assumed secure
routing. It compares the same query against the original [R8](../../conformance/behavior/ACCESS.md)
absent, visible and revoked controls, checking status, application headers
and body bytes. Expect unavailable, `after-report-4`, unavailable. Exit 0
means these three comparisons matched; 1 means disagreement, 2 means no
usable comparison. Other failures are not passes. The [tests](../../conformance/http-status/test_status.py)
include stale replies and a disclosing header. Synthetic snapshots are not
an identity provider, durable journal, network test or proof of no business
effects. Independent implementation and two-way verification remain open
[here](https://github.com/open-data-agent-platform/odap-protocol/issues/6).

## Optional local transport rehearsal

[Transport review 0.1-draft.1](../../conformance/http-status/exercise_tls.py)
adds a real mutual TLS handshake and HTTP/1.1 framing to the same synthetic
Inspector. It does not change this binding or deploy an endpoint. Use the
Python environment above, a private temporary directory and a trusted
OpenSSL 3 command (tested with 3.5.6). Both commands accept
`--openssl PATH` to select that executable. Never accept an executable
or trust configuration from submitted evidence.

```sh
python -I -B conformance/http-status/exercise_tls.py
python -I -B conformance/http-status/test_tls.py -v
```

The [local fixture](../../conformance/http-status/local_tls.py) creates
a disposable test issuer, server and two client identities. The temporary
files are removed after loading the TLS contexts. Only the test issuer is
trusted. The host names are synthetic. All exchanges use local socket
pairs; there is no configurable destination, deployed listener, production
identity or change to the machine trust store.

- No client certificate and a mismatched server name must stop during
  authentication. Neither sends an HTTP query; snapshotReads is null.
- A different authenticated client has no reader mapping. It receives
  the same unavailable response without reading the inspection index.
- On one authenticated connection, repeat the same F2 query through
  absence, visibility and revocation. Each request must read a fresh
  snapshot. Compare the HTTP status, complete parsed header list including
  Content-Length, and body bytes to the fixed R8 controls.
- Duplicate media headers, coding, 4097 bytes, malformed JSON and an
  unsupported extension must fail before lookup (415, 415, 413, 400, 422).

Require exit 0, matched true and all eleven cases. Exit 1 indicates a
difference. Exit 2 means no usable comparison; a timeout, incomplete
report or missing dependency is not a pass. The [regressions](../../conformance/http-status/test_tls.py)
also cover stale replay, unexpected response metadata and connection loss.
Do not infer zero business effects from snapshot counts. This fixed
transport exercise is not a general HTTP server, deployment security test,
independent implementation or demonstration of interoperability.
