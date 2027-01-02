import assert from "node:assert/strict";
import { KeyObject, randomUUID, webcrypto } from "node:crypto";
import { readFileSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { exercise } from "./exercise.mjs";
import { reviewOrigin } from "./review.mjs";

const release = "SemanticRelease:sales-r1";
const first = "EvidenceReceipt:after-receipt-1";
const last = "EvidenceReceipt:after-receipt-4";
const unknown = "INSUFFICIENT_EVIDENCE";
const read = ({ input, control, roster, statements }) => reviewOrigin(input, control, roster, statements);

test("two fixed archives: designated statements only, no execution or delivery inference", async () => {
  for (const id of ["F1", "F2"]) {
    const lab = await exercise(id);
    const before = Buffer.from(lab.input);
    const actual = read(lab);
    assert.equal(actual.scope, "ARCHIVE_STATEMENTS_ONLY");
    assert.equal(actual.origin, "VERIFIED");
    assert.equal(actual.execution, unknown);
    assert.equal(actual.delivery, unknown);
    assert.equal(actual.independentReview, null);
    assert.deepEqual(actual.objects.map(o => o.sequence),
      id === "F1" ? [null, null, null, 1] : [null, null, null, 1, 2, 3, 4]);
    assert.ok(actual.objects.every(o => o.status === "VERIFIED"));
    assert.deepEqual(lab.input, before);
  }
});

test("wrong bytes, scope or inspection permission never query the roster or proofs", async () => {
  const { input, control } = await exercise("F2");
  const forbidden = new Map();
  forbidden.get = () => assert.fail("unexpected evidence lookup");
  const check = (bytes, settings) => assert.equal(
    reviewOrigin(bytes, settings, forbidden, forbidden).outcome, "NOT_COMPARED");
  check(Buffer.concat([input, Buffer.from("\n")]), control);
  check((await exercise("F1")).input, control);
  for (const change of [{ mayInspect: false }, { mayInspect: 1 }, { runId: "" }, { snapshotId: "bad id" },
    { caseId: "F1" }, { tenantId: "other" }, { requestId: "other" }, { intentId: "other" }]) {
    check(input, { ...control, ...change });
  }
  for (const key of Object.keys(control.actors)) {
    check(input, { ...control, actors: { ...control.actors, [key]: "other" } });
  }
});

test("every role and receipt is required even when all other signatures match", async () => {
  const lab = await exercise("F2");
  for (const slot of lab.roster.keys()) {
    const proofs = new Map(lab.statements);
    proofs.delete(slot);
    const actual = read({ ...lab, statements: proofs });
    assert.equal(actual.origin, unknown);
    assert.equal(actual.objects.filter(o => o.status === "VERIFIED").length, 6);
  }
  assert.equal(read({ ...lab, roster: null }).origin, unknown);
  assert.equal(read({ ...lab, statements: {} }).origin, unknown);
});

test("ineligible or differently scoped roster entries do not select a proof", async () => {
  const lab = await exercise("F2");
  const original = lab.roster.get(last);
  const lookup = lab.statements.get.bind(lab.statements);
  lab.statements.get = slot => {
    assert.notEqual(slot, last);
    return lookup(slot);
  };
  for (const change of [{ eligible: false }, { eligible: 1 }, { publicKey: null },
    ...["kind", "role", "runId", "tenantId", "objectId", "snapshotId"].map(k =>
      ({ binding: { ...original.binding, [k]: "other" } }))]) {
    lab.roster.set(last, { ...original, ...change });
    assert.equal(read(lab).objects.at(-1).basis, "NO_ELIGIBLE_ISSUER");
  }
});

test("the documented F1 statement bytes work in both editions", async () => {
  const [example, translated] = ["README.md", "README.zh-CN.md"].map(name =>
    readFileSync(new URL(name, import.meta.url), "utf8").split(/\r?\n/).find(line => line.startsWith('["archive-origin:')));
  assert.ok(example);
  assert.equal(example, translated);
  const { subtle } = webcrypto;
  const pair = await subtle.generateKey("Ed25519", false, ["sign", "verify"]);
  const signature = await subtle.sign("Ed25519", pair.privateKey, Buffer.from(example));
  const lab = await exercise("F1");
  const pin = lab.roster.get(release);
  const context = { runId: "round-1", snapshotId: "archive-1" };
  Object.assign(lab.control, context);
  Object.assign(pin.binding, context);
  pin.publicKey = KeyObject.from(pair.publicKey);
  lab.statements.set(release, Buffer.concat([Buffer.from(JSON.parse(example).at(-1), "hex"), Buffer.from(signature)]));
  const result = read(lab);
  assert.equal(result.objects[0].status, "VERIFIED");
  assert.equal(result.origin, unknown);
});

test("a new run or snapshot with the same keys requires fresh statements", async () => {
  for (const key of ["runId", "snapshotId"]) {
    const lab = await exercise("F1");
    lab.control[key] = randomUUID();
    for (const pin of lab.roster.values()) pin.binding[key] = lab.control[key];
    const actual = read(lab);
    assert.ok(actual.objects.every(o => o.basis === "UNAUTHENTICATED_STATEMENT"));
  }
});

test("the same release ID does not let F1 speak for F2", async () => {
  const before = await exercise("F1"), after = await exercise("F2");
  after.roster.get(release).publicKey = before.roster.get(release).publicKey;
  after.statements.set(release, before.statements.get(release));
  assert.equal(read(after).objects[0].basis, "UNAUTHENTICATED_STATEMENT");
});

test("swapped receipt, changed digest or supplied key is not an authenticated conflict", async () => {
  const lab = await exercise("F2");
  const original = lab.statements.get(last);
  const changed = Buffer.from(original);
  changed[0] ^= 1;
  for (const proof of [lab.statements.get(first), changed, original.subarray(1),
    { statement: original, publicKey: lab.roster.get(last).publicKey }]) {
    lab.statements.set(last, proof);
    assert.equal(read(lab).origin, unknown);
  }
});

test("authenticated snapshot disagreement remains visible with an unrelated gap", async () => {
  const lab = await exercise("F2", { otherSnapshot: last });
  lab.statements.delete(first);
  const actual = read(lab);
  assert.equal(actual.origin, "CONTRADICTED");
  assert.equal(actual.objects[3].status, unknown);
  assert.equal(actual.objects.at(-1).basis, "SNAPSHOT_CONFLICT");
  assert.equal(actual.delivery, unknown);
});

test("an authenticated issuer mismatch is not a successful origin check", async () => {
  const result = read(await exercise("F1", { otherIssuer: release }));
  assert.equal(result.origin, "CONTRADICTED");
  assert.equal(result.objects[0].basis, "ISSUER_CONFLICT");
});

test("command emits only the two scoped summaries", () => {
  const result = spawnSync(process.execPath, [fileURLToPath(new URL("exercise.mjs", import.meta.url))],
    { encoding: "utf8", timeout: 15000 });
  assert.equal(result.status, 0);
  assert.equal(result.signal, null);
  assert.equal(result.stderr, "");
  assert.doesNotMatch(result.stdout, /demo-tenant|publicKey|privateKey|signature|[a-f0-9]{64}|reporter-a/);
  const rows = result.stdout.trim().split("\n").map(line => JSON.parse(line));
  assert.deepEqual(rows.map(r => r.case), ["F1", "F2"]);
  assert.ok(rows.every(r => r.synthetic === true && r.origin === "VERIFIED"));
});
