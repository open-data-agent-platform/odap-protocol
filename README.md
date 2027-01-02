# ODAP | Open Semantic Governance Protocol for Enterprise AI Agents

[Simplified Chinese](README.zh-CN.md)

**Any Agent. Any Data Platform. Verifiable Governance.**

## What ODAP is for

ODAP (Open Data Agent Platform) proposes a vendor-neutral protocol for deciding what an AI agent
may do with enterprise data and what evidence it must leave behind.
It connects the business meaning of a request to permission to act and permission to share the result.
The goal is for two teams using different agents and data platforms to compare the same decision
without having to adopt the same gateway.

**Core v1.0-draft.1 · Public review · 31 December 2026.** Not a ratified standard.

[Read the specification][core] · [Compare two traces][cases] · [Run the offline rehearsal](conformance/SELFCHECK.md) · [Compatibility matrix](COMPATIBILITY.md) · [Review the proposal][proposal] · [Build an independent implementation][q6]

### Why ODAP?

At 08:59 a manager approves a sales report. At 09:00 the analyst loses access.
At 09:01 the agent is ready to run. Should the query still run?

**No.** The draft requires the executor to check current authority before claiming the attempt.
If the query already succeeded but the recipient has since lost access, keep the record of success
and withhold the result. Those are different outcomes, and an auditor needs to tell them apart.

The same problem arises when the report name stays the same but the definition of a sale changes.
An approval for paid orders does not authorize a new definition that also counts pending orders.

## The five ODAP principles

The [Five Musts][principles] guide the design. They are not a certification checklist for this draft.

| Principle | Question an implementation should answer |
| --- | --- |
| Open | Can another team interpret the exchange without using our Gateway? |
| Semantic | Which reviewed definition did the data platform actually use? |
| Governed | Who could act for whom, on which resource, and at what instant? |
| Auditable | Which observations support each decision, and what is still unknown? |
| Cost-controlled | Which limits were enforced, what was consumed, and what remains unpriced? |

## Conceptual architecture

The roles below are responsibilities, not mandatory services.
A gateway can enforce them, or a deployment can distribute them across existing systems.

```mermaid
flowchart TD
    A["Agent or application"] -->|"Direct request or tool call, e.g. MCP"| B["Requester"]
    B --> C["Authority: check identity, delegation and policy"]
    P["Publisher: reviewed definition"] --> C
    C -->|"Allow and contract"| D["Executor: recheck and claim once"]
    P --> D
    D -->|"Bounded read"| E["Enterprise data platform"]
    E -->|"Result inside the trust boundary"| F["Discloser: recheck recipient"]
    F -->|"Only if authorized"| G["Recipient"]
    D -.-> H["Reporter: record observations"]
    F -.-> H
    H --> I["Inspector and verifier"]
```

## Protocol scope

The first profile, [Governed Read][profile], counts rows on one released resource for a verified tenant, an exact status
and a UTC interval that includes the start but excludes the end. It permits one attempt
and at most one aggregate row. It does not authorize arbitrary SQL, joins or writes.

Four messages carry the conversation: `AuthorizationRequest`, `AuthorizationDecision`,
`ExecutionReport` and `StatusQuery`. A status lookup cannot grant access or trigger a new read.

### Authorization and policy

Three records connect the decisions:

| Record | What it fixes |
| --- | --- |
| Semantic Release | The reviewed source, definition, dependencies, filters, units and scope |
| Approval Contract | One allowed attempt, its actors, purpose, limits, policy revision and validity interval |
| Evidence Receipt | One observed event, its prior link, supporting references and explicit evidence gaps |

The authority checks the resource's actual tenant and each delegation.
A delegated action must fit every applicable grant. A role in one tenant grants nothing in another.
Where policy requires human approval, that approval does not replace a current authorization check.

| Decision | What happens next |
| --- | --- |
| `allow` | Issue one contract. Check again at claim and dispatch. |
| `deny` | Stop. No contract is issued. |
| `hold` | Stop while required evidence or enforcement is unavailable. |
| `review` | Seek a fresh decision because the approval basis changed. |

Expiry at the check instant blocks use. A rollback does not revive an expired, consumed or revoked grant.
If a dispatch acknowledgment is lost, investigate the original attempt. A new request ID is not a retry permit.

### Evidence and audit

Start with two synthetic traces. No Gateway or database is needed to read them.

| Trace | What to inspect | What not to infer |
| --- | --- | --- |
| [F1: access revoked before claim][f1] | An initial `allow` followed by `CLAIM_BLOCKED` | The file alone cannot prove zero backend sends. |
| [F2: access revoked before delivery][f2] | `RESULT_OBSERVED` followed by `RELEASE_DENIED` | A successful job is not evidence of delivery. |

A verifier reports structure, reference integrity, authenticated origin, execution and delivery separately.
A valid file can still lack trusted observations. Missing evidence is not a negative observation.
The first profile budgets one read attempt. A blocked claim consumes none; a confirmed claim
consumes one even if dispatch is stopped. Unknown monetary cost is not zero.

## How ODAP fits existing AI systems

| Existing system | Its responsibility | What the draft asks an implementation to check |
| --- | --- | --- |
| Agent framework or MCP tool | Propose an action | Who delegated it, for which purpose and recipient? |
| Identity provider and policy engine | Authenticate actors and evaluate policy | Is each grant still valid for this tenant and action? |
| Catalog or semantic layer | Publish definitions | Does the deployed definition match the approved revision? |
| Query engine | Run the bounded read | What ran, and may the recipient receive its result now? |

A tool call is not proof of permission. The original snapshot defines neither an MCP binding nor a network API.
Compatibility with a particular framework or platform needs its own evidence.

## Maturity and versions

The following links point to the [same review snapshot][draft] (`14f6b35`), not a moving branch.
The proposed requirements live in the draft documents, not in this overview.

| Read in order | Version | What it defines |
| --- | --- | --- |
| [Core Protocol][core] | 1.0-draft.1 | Roles, trust boundaries and obligations CP-01 through CP-08 |
| [Governed Read][profile] | 0.1-draft.1 | The first required profile: one bounded read and its state transitions |
| [JSON file binding][binding] | 0.1-draft.1 | Offline exchange, version selection and reference checks B-01 through B-03 |
| [JSON Schema][schema] | Draft 2020-12 | Schema dialect for the trace, not the protocol version |

These artifacts are under review. The file binding is for offline inspection, not live execution.

**Separate proposal:** [HTTP status inspection](bindings/http-status/README.md) and
[OpenAPI](bindings/http-status/openapi.json) cover read-only lookups after a lost reply.
Try the offline access and revocation checks. No service is deployed by this proposal.

## ODAP ecosystem

- **[ODAP Protocol][draft]** hosts the proposed requirements and review materials.
- **[ODAP Gateway][gateway]** is a reference implementation, not a prerequisite.
  Explore its [governed read walkthrough][replay] and [offline evidence verifier][verifier].
  These use Gateway artifacts; do not assume they accept this draft's JSON binding.
- **[Awesome ODAP][awesome]** maintains the principles, evaluation material and ecosystem directory.
  A listing does not indicate protocol conformance or endorsement.

The protocol, Gateway and any commercial offering have separate release and licensing decisions.
No commercial product is required to implement the draft.

## Specification and conformance

Choose a role in [Core][core], follow its obligations in [Governed Read][profile], then use the
[binding][binding] to check an exchange. A schema check alone cannot verify a decision.

**Try a counterexample:** on a copy of F1, change only `contract.scope.recipientId` to `team-b`.
The schema can still accept the file. The binding check must reject the scope mismatch as
`REFERENCE_CONFLICT`. This is [case F5][cases]. Never execute a trace as a command.

| Status | Scope |
| --- | --- |
| Defined in the draft | [Eight file checks and eight behavior scenarios][cases] with proposed outcomes |
| File self-check | [Run F1–F8](conformance/python/README.md). All eight matched their expected outcomes on the [pinned reader](COMPATIBILITY.md), including expected refusals. |
| Behavior | [R1](conformance/behavior/README.md), [R2](conformance/behavior/DELIVERY.md), [R3](conformance/behavior/CONTENTION.md), [R4](conformance/behavior/DEPLOYMENT.md), [R5](conformance/behavior/RECOVERY.md), [R6](conformance/behavior/ACKNOWLEDGMENT.md) and [R7–R8](conformance/behavior/ACCESS.md) observation reviewers are available. A tool is not a verified implementation. |
| Gateway preview | The [unaltered paid-orders export](COMPATIBILITY.md) failed direct parsing as a single Governed Read history. This does not test enforcement. |
| Exchange | [Two-way exercise](conformance/exchange/README.md) available. Independent interoperability, complete coverage and certification are not established. |

To test behavior, compare the authorization ledger, backend observations and recipient outputs.
For interoperability, exchange in both directions without sharing core governance logic.
Record the exact revisions, roles, expected and observed results, and unresolved differences.

## Public review topics

Seven technical discussions and one implementation invitation are open for feedback.

| I want to… | Where to start |
| --- | --- |
| Challenge a decision | [Execution versus disclosure][q2] · [Revocation][q3] · [Changed meaning][q4] |
| Review a trust boundary | [Evidence][q5] · [Identity and delegation][q7] |
| Compare implementations | [Implementation invitation][q6] · [Binding changes][q8] · [Recovery][q9] |
| Suggest a specification change | Comment on [the draft PR][proposal] or start an [RFC discussion][issues]. |

## Community governance and contributions

Start with an existing discussion or open a request for comments (RFC).
For a useful review, include:

1. The draft revision, clause, role and a synthetic example with expected and observed decisions.
2. A proposed change or counterexample, alternatives and the impact on privacy, security and interoperability.
3. Whether the change alters a requirement or only clarifies wording. Link the discussion in the pull request.

Merging text does not ratify a standard. No independent committee approval or certification is claimed.

## Proposed roadmap

| Stage | Evidence to look for |
| --- | --- |
| Public review (current) | Clause-level feedback and reproducible counterexamples |
| Independent implementation | A team implements a declared role using only public materials and reports gaps |
| Interoperability | Two implementations exchange traces both ways and compare decisions, including failures |
| Version decision | Review remaining differences, compatibility and licensing before proposing a stable version |

These are proposed steps, not delivery dates or a commitment to ratify the draft.

## Security and licensing

### Security and trust

Keep credentials, customer data, private logs and sensitive security details out of public issues.
Use synthetic examples. For a suspected vulnerability, confirm a private reporting channel before sharing details.
Evaluate identity checks, least privilege, enforcement and failure behavior in the deployment itself.
An audit record alone proves neither authorization nor safe execution.

### Licensing

In this revision, original specification prose, documentation and diagrams use
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); code, schemas, synthetic
fixtures and tests use [Apache-2.0](LICENSE). See [scope and exceptions](LICENSE-SPEC).
Citing the revision is recommended for reproducibility, not an extra license condition.
The [original review snapshot][draft] remains unchanged.

See [contribution origin and review](CONTRIBUTING.md), [names and compatibility claims](TRADEMARKS.md)
and [patent policy questions](PATENT-POLICY.md). No separate patent policy has been adopted.

[core]: https://github.com/open-data-agent-platform/odap-protocol/blob/14f6b35c53aa9c26c0e22370e80644c8178ddf71/spec/core.md
[profile]: https://github.com/open-data-agent-platform/odap-protocol/blob/14f6b35c53aa9c26c0e22370e80644c8178ddf71/profiles/governed-read.md
[binding]: https://github.com/open-data-agent-platform/odap-protocol/blob/14f6b35c53aa9c26c0e22370e80644c8178ddf71/bindings/json.md
[schema]: https://github.com/open-data-agent-platform/odap-protocol/blob/14f6b35c53aa9c26c0e22370e80644c8178ddf71/schemas/read-trace.schema.json
[cases]: https://github.com/open-data-agent-platform/odap-protocol/blob/14f6b35c53aa9c26c0e22370e80644c8178ddf71/conformance/README.md
[f1]: https://github.com/open-data-agent-platform/odap-protocol/blob/14f6b35c53aa9c26c0e22370e80644c8178ddf71/examples/revoked-before-claim.json
[f2]: https://github.com/open-data-agent-platform/odap-protocol/blob/14f6b35c53aa9c26c0e22370e80644c8178ddf71/examples/revoked-before-delivery.json
[draft]: https://github.com/open-data-agent-platform/odap-protocol/tree/14f6b35c53aa9c26c0e22370e80644c8178ddf71
[proposal]: https://github.com/open-data-agent-platform/odap-protocol/pull/1
[issues]: https://github.com/open-data-agent-platform/odap-protocol/issues
[q2]: https://github.com/open-data-agent-platform/odap-protocol/issues/2
[q3]: https://github.com/open-data-agent-platform/odap-protocol/issues/3
[q4]: https://github.com/open-data-agent-platform/odap-protocol/issues/4
[q5]: https://github.com/open-data-agent-platform/odap-protocol/issues/5
[q6]: https://github.com/open-data-agent-platform/odap-protocol/issues/6
[q7]: https://github.com/open-data-agent-platform/odap-protocol/issues/7
[q8]: https://github.com/open-data-agent-platform/odap-protocol/issues/8
[q9]: https://github.com/open-data-agent-platform/odap-protocol/issues/9
[gateway]: https://github.com/open-data-agent-platform/odap-gateway
[replay]: https://github.com/open-data-agent-platform/odap-gateway/tree/main/examples/governed-read/paid-orders
[verifier]: https://github.com/open-data-agent-platform/odap-gateway/blob/main/docs/EVIDENCE_VERIFIER.md
[awesome]: https://github.com/open-data-agent-platform/awesome-odap
[principles]: https://github.com/open-data-agent-platform/awesome-odap/blob/main/RUBRIC.md
