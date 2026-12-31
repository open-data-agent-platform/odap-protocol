# ODAP Core Protocol

**ODAP (Open Data Agent Platform) · The Open Semantic Governance Protocol for Enterprise AI Agents.**

Any Agent. Any Data Platform. Verifiable Governance.

**v1.0-draft.1 · Public working draft · 2026-12-31.** Open for technical review. Not a ratified standard, release candidate, certification program, or claim of cross-vendor compatibility.

A manager approves a sales report at 08:59. Data access is revoked at 09:00. At 09:01, should the agent run the query? **No.** If the query already ran, should it send the result? **Not without a fresh disclosure check.** Those outcomes require different evidence.

## Read the candidate

1. [Core Protocol v1.0-draft.1](spec/core.md) defines the trust boundary, identity and delegation, immutable objects, authorization, retries and evidence.
2. [Governed Read v0.1-draft.1](profiles/governed-read.md) defines the first bounded operation and the decisions to compare across implementations.
3. [JSON file binding v0.1-draft.1](bindings/json.md) and its [JSON Schema](schemas/read-trace.schema.json) describe one portable review trace. No running Gateway or database is required.
4. Compare the [review cases](conformance/README.md) and synthetic examples. A schema match alone cannot demonstrate authorization, actual execution or delivery.

ODAP defines observable decisions, not an identity provider, SQL dialect, policy engine or user interface. The [Gateway](https://github.com/open-data-agent-platform/odap-gateway) is a reference implementation under separate versioning, not the source of normative requirements. [Awesome ODAP](https://github.com/open-data-agent-platform/awesome-odap) maintains principles and the ecosystem directory.

## Review and status

The draft is a proposal for independent implementation. The first binding covers offline review, not a production API. Independent interoperability, complete conformance coverage, trust-provider bindings and a stable API remain open. No software or specification license is inferred from the related repositories.

Please [open an issue](https://github.com/open-data-agent-platform/odap-protocol/issues/new) with a clause ID, actor, synthetic input, expected decision, conflicting interpretation and proposed correction. Do not post credentials, personal data, private logs or business results. Changes go through reviewed pull requests. Pin the exact Git commit for experiments; drafts can change.
