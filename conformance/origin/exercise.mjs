// Synthetic signers use only fresh, non-extractable in-memory signing keys.
import { createHash, KeyObject, randomUUID, webcrypto } from "node:crypto";
import { readFileSync } from "node:fs";
import { reviewOrigin } from "./review.mjs";

export async function exercise(caseId, changes = {}) {
  if (caseId !== "F1" && caseId !== "F2") throw new Error("Expected F1 or F2");
  const first = caseId === "F1";
  const filename = first ? "revoked-before-claim.json" : "revoked-before-delivery.json";
  const input = readFileSync(new URL("../../examples/" + filename, import.meta.url));
  const digest = createHash("sha256").update(input).digest();
  const expected = first ? "24cb2a02729b8968e176bdc210bbd338a37960e8536dd4c2824e26a99116e8ed"
    : "0455827f41630fa38cbf3e6eac48c48172f35d5525f3121a6c5fd84e60c94c5a";
  if (digest.toString("hex") !== expected) throw new Error("Expected original archive");
  const stem = first ? "before" : "after";
  const context = {
    caseId, runId: randomUUID(), snapshotId: randomUUID(), tenantId: "demo-tenant",
    requestId: stem + "-request", intentId: stem + "-intent",
    actors: { callerId: "client-a", principalId: "analyst-a", agentId: "agent-a",
      delegationRef: "delegation-a", audienceId: "reader-a", recipientId: "team-a" },
  };
  const roster = new Map(), statements = new Map();
  const { subtle } = webcrypto;

  // Scope and object assignments come from the exercise, not the archive.
  async function issue(role, items) {
    const pair = await subtle.generateKey("Ed25519", false, ["sign", "verify"]);
    for (const [kind, objectId] of items) {
      const slot = kind + ":" + objectId;
      const issuerId = changes.otherIssuer === slot ? "other-issuer" : role + "-a";
      const binding = structuredClone({ ...context, role, kind, objectId });
      roster.set(slot, { binding, issuerId, eligible: true, publicKey: KeyObject.from(pair.publicKey) });
      const claim = changes.otherSnapshot === slot ? createHash("sha256").update("different").digest() : digest;
      const fields = [
        "archive-origin:0.1-draft.1", caseId, context.runId, context.snapshotId, "demo-tenant",
        stem + "-request", stem + "-intent", "client-a", "analyst-a", "agent-a",
        "delegation-a", "reader-a", "team-a", role, kind, objectId, issuerId, claim.toString("hex"),
      ];
      const signature = await subtle.sign("Ed25519", pair.privateKey, Buffer.from(JSON.stringify(fields)));
      statements.set(slot, Buffer.concat([claim, Buffer.from(signature)]));
    }
  }
  await issue("publisher", [["SemanticRelease", "sales-r1"]]);
  await issue("authority", [["AuthorizationDecision", stem + "-decision"], ["ApprovalContract", stem + "-contract"]]);
  await issue("reporter", (first ? [1] : [1, 2, 3, 4]).map(i => ["EvidenceReceipt", stem + "-receipt-" + i]));
  return { input, control: { ...context, mayInspect: true }, roster, statements };
}

if (import.meta.main) {
  try {
    for (const id of ["F1", "F2"]) {
      const { input, control, roster, statements } = await exercise(id);
      const result = reviewOrigin(input, control, roster, statements);
      console.log(JSON.stringify({ synthetic: true, ...result }));
      if (result.origin !== "VERIFIED") process.exitCode = 1;
    }
  } catch {
    console.error("Origin exercise unavailable");
    process.exitCode = 2;
  }
}
