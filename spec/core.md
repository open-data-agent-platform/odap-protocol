# ODAP Core Protocol v1.0-draft.1

Public working draft for review, 2026-12-31. The words **MUST**, **MUST NOT**, **SHOULD** and **MAY** express requirements of this candidate only. A MUST is required for the stated role and profile. Departures from SHOULD require a recorded reason. MAY is optional.

## 1. Scope and responsibility

An implementation declares its roles, Core version, profile, binding and capabilities. Only the duties of those roles apply. An end-to-end deployment must account for every required duty. Products may combine roles, but must not turn a self-assertion into independent evidence.

| Role | Responsibility |
| --- | --- |
| Publisher | Fix the reviewed meaning and release scope. Publishing grants no access. |
| Requester | Identify one business intent and submit a concrete action for a single attempt. |
| Authority | Authenticate and authorize the actors, action and obligations. Issue the decision and any contract. |
| Executor | Recheck current authority and deployed meaning, claim once, and control dispatch. |
| Discloser | Keep results inside the trusted boundary until current recipient authority and release conditions are established. |
| Reporter | Append evidence of observations. Reporting cannot authorize or cause a business action. |
| Inspector | Return a read-only view under separate current inspection rights. |
| Verifier | Describe what can be verified and which facts remain unproven. |

## CP-01. Identity and delegation

The authority, executor, discloser and inspector MUST obtain trusted time, tenant, verified caller, intended audience and the applicable trust policy independently of the request. They MUST distinguish the caller, represented principal, delegated agent, recipient and actual execution identity. A resource's tenant MUST come from trusted resource ownership, not merely a submitted tenant or an owner role.

For delegated calls each required hop MUST be authenticated, in force, unrevoked and scoped to the next actor, audience, resource, action and purpose. Effective permissions are the intersection, never the union, of these grants and current policy. A missing or invalid delegation cannot fall back to the caller's own authority. An actor mismatch MUST fail closed. Trusted identity transport is deployment-specific; an identifier or matching digest is not authentication.

## CP-02. Semantic Release

A Semantic Release is an immutable, tenant-scoped record of a reviewed business definition. It MUST identify its publisher, release, source and revision, applicable resource, review evidence, definition, units, grain, time convention, window, filters and dependencies. The profile defines how to compare them.

The authority and executor MUST compare the approved release against trusted evidence of the version actually in effect. The discloser MUST check the actual version used and its current eligibility for the recipient. Equal display names, predicted deployments and matching field types are insufficient. A change in meaning requires fresh approval. Missing deployment evidence blocks the affected operation. A rollback cannot revive expired, consumed or revoked authority. An unrelated release with no changed dependencies is evaluated independently.

## CP-03. Approval Contract

An AuthorizationRequest MUST bind a tenant, one request ID, one business intent ID, the verified actor scope, the complete action, target release, purpose, recipient and requested limits. The authority MUST issue one immutable AuthorizationDecision for the attempt, with a reason, decision time and policy revision.

| Decision | Reason | Effect |
| --- | --- | --- |
| allow | APPROVED | Bind exactly one Approval Contract. Recheck before use. |
| deny | DENIED | No contract, claim, dispatch or disclosure. |
| hold | UNAVAILABLE | Required trusted evidence or enforcement is unavailable. No effect. |
| review | REAPPROVAL_REQUIRED | An approval basis changed. No effect; seek a new decision. |

The contract MUST bind the decision, request, intent, issuer, authority basis, actor scope, exact action including parameters and limits, release, policy revision, obligations, validity interval and use limit. At time t it is valid only when validFrom <= t < expiresAt. It MUST NOT enlarge a delegated grant. Only the authority may issue it. A prior allow, a UI approval or a transcript cannot substitute for a current check.

Immediately before an irreversible effect, the responsible role MUST recheck the relevant identity, grant, policy, scope, release, obligations and time. Known revocation, expiry or forbidden use wins over a previously successful check. Uncertainty never becomes permission. A change after claim may block dispatch without restoring the consumed claim.

## CP-04. Enforcement

Each obligation MUST identify its enforcement stage and responsible role. Before crossing that stage the role MUST establish that it can enforce the obligation and record its outcome. Failure or missing evidence blocks the effect. Examples include tenant and time filters at execution, recipient restrictions at disclosure, and a reservation limit before dispatch. A successful job is not permission to send, cache, log or display its result.

## CP-05. Messages and states

The four message kinds are AuthorizationRequest, AuthorizationDecision, ExecutionReport and StatusQuery. A decision answers the request. An execution report references the decision and a new receipt. A query asks for existing status only. A query response is a read-only reference to the original decision or report, not a new decision or event. The [first profile](../profiles/governed-read.md) fixes the permitted transitions.

Record the decision, claim, dispatch, provider outcome, result availability, disclosure, delivery and cost separately. A cancellation request is not cancellation. An accepted job is not success. A missing receipt is not proof of non-execution. Record estimates, reservations, enforceable ceilings and observed bills separately with units and source references. Unknown or unpriced amounts MUST NOT be treated as zero.

## CP-06. Repetition and recovery

IDs are opaque and case-sensitive. Identity includes tenant and object or message type. An intent identifies the business operation; a request identifies one attempt. The receiver MUST authenticate and check access before returning any remembered outcome. Identical retransmission under the same identity is idempotent. Different content for the same identity is a conflict, not an update. Never overwrite earlier evidence.

The executor MUST serialize the last eligibility check and the claim, or provide equivalent durable exclusion. A retry must not create a second claim, dispatch or delivery. A new request ID must not bypass a pending or unknown attempt for the same intent. Where acknowledgment is lost, query the original references. Only confirmed absence of dispatch permits considering a separately authorized replacement attempt. A new approval MUST NOT silently reactivate an old contract.

## CP-07. Evidence Receipt

A receipt MUST identify its issuer, scope, request, intent, decision, release, contract if any, sequence, prior link, observed event, reason, time and supporting references or explicit gaps. Record the actual execution identity, job and action, release used, result origin and delivery evidence when applicable. Do not invent provider IDs or observations for events that did not occur. Later facts append; they never erase uncertainty or denial from the record.

A verifier MUST distinguish (1) structure, (2) reference integrity, (3) authenticated origin, (4) actual execution and (5) delivery. For each it reports verified, contradicted, insufficient evidence or not applicable, with the basis. A local data match proves neither the source nor the truth of the assertion. A verifier MUST NOT cause execution or delivery. Status reports and examples MUST NOT carry business values or credentials.

## CP-08. Version and failure handling

A binding MUST identify the Core, profile and binding versions and any mandatory extensions. Unsupported versions or required capabilities fail as UNSUPPORTED; no silent downgrade. An optional extension must not relax a required duty. Preserve originals across migrations and record the mapping and any lost guarantees.

Process failures in this order: malformed input (INVALID_MESSAGE), unsupported version or capability (UNSUPPORTED), insufficient access (ACCESS_DENIED), conflicting identity or link (REFERENCE_CONFLICT), identical retry (DUPLICATE), missing prior history (HISTORY_GAP), illegal transition (INVALID_TRANSITION), and insufficient observation (EVIDENCE_GAP). Stop on the first applicable failure without advancing the affected state. For a well-formed supported status query, inaccessible, absent or ambiguous targets all return STATUS_UNAVAILABLE. Do not disclose a resource's existence. These processing outcomes are not additional authorization decisions.
