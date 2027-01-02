// Optional detached statements about the two fixed public archives only.
import { createHash, KeyObject, verify } from "node:crypto";
import { isDeepStrictEqual } from "node:util";

const version = "archive-origin:0.1-draft.1";
const pins = new Map([
  ["F1", "24cb2a02729b8968e176bdc210bbd338a37960e8536dd4c2824e26a99116e8ed"],
  ["F2", "0455827f41630fa38cbf3e6eac48c48172f35d5525f3121a6c5fd84e60c94c5a"],
]);
const unknown = "INSUFFICIENT_EVIDENCE";
const rejected = () => ({ version, outcome: "NOT_COMPARED" });
const id = value => typeof value === "string" && /^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$/.test(value);

function inspect(context, role, object, sequence, roster, statements) {
  const kind = object.kind;
  const objectId = kind === "AuthorizationDecision" ? object.messageId : object.id;
  const slot = kind + ":" + objectId;
  const finding = (status, basis) => ({ kind, sequence, status, basis });
  const expected = { ...context, role, kind, objectId };
  const pin = roster instanceof Map ? roster.get(slot) : undefined;
  if (!isDeepStrictEqual(pin?.binding, expected) || pin.eligible !== true || !id(pin.issuerId)
      || !(pin.publicKey instanceof KeyObject) || pin.publicKey.type !== "public"
      || pin.publicKey.asymmetricKeyType !== "ed25519") {
    return finding(unknown, "NO_ELIGIBLE_ISSUER");
  }

  // The statement supplies neither a key nor an identity, only a digest and signature.
  const proof = statements instanceof Map ? statements.get(slot) : undefined;
  if (!(proof instanceof Uint8Array) || proof.byteLength !== 96) {
    return finding(unknown, "NO_USABLE_STATEMENT");
  }
  const bytes = Buffer.from(proof);
  const digest = bytes.subarray(0, 32).toString("hex");
  const { caseId, runId, snapshotId, tenantId, requestId, intentId, actors } = context;
  const signed = Buffer.from(JSON.stringify([
    version, caseId, runId, snapshotId, tenantId, requestId, intentId, actors.callerId,
    actors.principalId, actors.agentId, actors.delegationRef, actors.audienceId, actors.recipientId,
    role, kind, objectId, pin.issuerId, digest,
  ]));
  if (!verify(null, signed, pin.publicKey, bytes.subarray(32))) {
    return finding(unknown, "UNAUTHENTICATED_STATEMENT");
  }
  // A conflicting claim needs an authenticated statement for this exact context.
  if (pin.issuerId !== object.issuerId) return finding("CONTRADICTED", "ISSUER_CONFLICT");
  if (digest !== pins.get(caseId)) return finding("CONTRADICTED", "SNAPSHOT_CONFLICT");
  return finding("VERIFIED", "DESIGNATED_SIGNER_ONLY");
}

export function reviewOrigin(input, control, roster, statements) {
  if (control?.mayInspect !== true || !pins.has(control.caseId)
      || !id(control.runId) || !id(control.snapshotId)
      || !(input instanceof Uint8Array) || input.byteLength > 1048576) return rejected();

  const bytes = Buffer.from(input);
  const { caseId, runId, snapshotId } = control;
  // Do not parse arbitrary submissions or resolve a roster from a submitted document.
  if (createHash("sha256").update(bytes).digest("hex") !== pins.get(caseId)) return rejected();
  const trace = JSON.parse(bytes.toString("utf8"));
  const { tenantId, requestId, intentId, request, release, decision, contract, reports } = trace;
  const context = { caseId, runId, snapshotId, tenantId, requestId, intentId, actors: request.scope };
  if (!isDeepStrictEqual(control, { ...context, mayInspect: true })) return rejected();

  const check = (role, item, sequence = null) => inspect(context, role, item, sequence, roster, statements);
  const objects = [
    check("publisher", release), check("authority", decision), check("authority", contract),
    ...reports.map(({ receipt }) => check("reporter", receipt, receipt.sequence)),
  ];
  const origin = objects.some(o => o.status === "CONTRADICTED") ? "CONTRADICTED"
    : objects.every(o => o.status === "VERIFIED") ? "VERIFIED" : unknown;
  return { version, case: caseId, scope: "ARCHIVE_STATEMENTS_ONLY", origin, objects,
    execution: unknown, delivery: unknown, independentReview: null };
}
