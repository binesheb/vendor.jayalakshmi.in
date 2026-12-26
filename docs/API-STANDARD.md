# API standard — credential foundation implemented; business resources proposed

## Current route coverage matrix (source 765cb461a6db9cd417177cd3bc8284f8b3c1780e, 2026-12-25)
No versioned REST business API was present in reviewed `config/urls.py`. `/health/` returns a service health response, not business data. Browser routes are not public integration APIs. The following map points to existing SRM IDs; no new scope or implementation approved. Preserve same domain validation in UI and API.

| SRM scope | Existing UI/source | Planned authorized pull | Planned authorized push | Gate |
|---|---|---|---|---|
| SRM-141 Vendor API | `admin/accounts/`, profile/actions | scoped vendor profile/contact/status | create/update/disable only authorized admin; no password disclosure or raw delete | Proposed |
| SRM-142 Product masters API | `admin/catalog/` masters/showrooms | filtered active masters | validated idempotent master create/update for authorized admin | Proposed |
| SRM-143 Submission API | `products/`, new/edit/photo/alternative | own submissions/status/photo, purchasing permitted read | draft/submit/alternative; separate photo upload; idempotency and validation | Proposed |
| SRM-144 Decision API | `purchase/review/` review detail | authorized decisions/history | explicit state transition with version check and actor audit; no arbitrary status writes | Proposed |
| SRM-145 Allocation API | `purchase/review/<uuid>/allocation/` | permitted allocations and quantities | transactional approved-only allocation, version and quantity validation | Proposed |
| SRM-146–148 Procurement/finance | PO, shipment, GRN, invoice/payment entities not present | role-scoped as later approved | domain-specific operations after separate business approval | Proposed |
| SRM-149 Reporting API | `reports/`, `admin/activity/`, notification inbox | scoped reconciled report/dashboards, read-only audit, own notifications | no report/audit mutation; only authorized notification acknowledgement where approved | Proposed |
| SRM-137–140, 150–156 foundation | no separate contract/credentials/webhooks identified | OpenAPI, examples and scoped integration reads | credential lifecycle, idempotency, bulk validation, signed callbacks as individually approved | Proposed |

API implementation acceptance: authentication and object/role/field authorization, shared domain rules, negative cross-vendor/showroom cases, versioned contract/examples, bounded pagination/filter, idempotency/concurrency and audit, valid/invalid requests, UI/source reconciliation and manual exact-commit evidence. Passwords, tokens, private document bytes and audit modification remain excluded from unrestricted read/write. No production API deployment in this change.


## D002 procurement endpoint contract outline
Proposed /api/v1 resources; endpoint paths finalised when each SRM API item is approved. Implement read/write at domain authorization level, not raw table CRUD. Resource operations: submissions (GET own/scoped, POST draft/batch/submit, private photo GET), review (GET queue/history, POST decision/alternative request), allocations (GET permitted version/projection, POST draft/confirm/revise/delivery groups), offers (GET thread, POST send/counter/accept/decline), POs (GET own issued/scoped, POST draft/submit/issue/amend/ack), shipments and receipts (GET scoped, POST dispatch/receipt/QC/disposition), master configuration/admin and reports (scoped filters, no arbitrary writes to audit/KPIs). Reference SRM-143–149; negotiation mapped SRM-070/146. Separate internal and vendor projections, no commercial internal-only remarks or central-only showroom breakdown exposed. No direct status writes. All business routes authenticated; credential scopes, actor and object policies, redaction, cursor pagination, version precondition and idempotency keys (same key/different payload conflict), structured validation errors, 409 stale updates, file content/bounds, concurrency and audit. UTC time/ISO 8601, decimal INR strings, stable UUID identifiers, OpenAPI examples and test cases. Document per-operation contract when approved. No API keys, endpoint implementation, or external integration created in D002. The prior compliance matrix relocated to COMPLIANCE.md.

## SRM-016 credential foundation — implemented
Current bearer-only endpoints: GET `/api/v1/identity/` (`identity:read`, self credential metadata only) and GET `/api/v1/status/` (`service:read`, authenticated service status). HTTPS required, expiry and revocation enforced, current eligible owner verified, unknown and missing scopes denied; no browser session authentication. No business data API is implemented by SRM-016. See [API credentials](API-CREDENTIALS.md) for full contract, credential lifecycle and acceptance evidence. All earlier endpoint outlines remain proposed.

SRM-017 provides only authenticated browser document routes; the SRM-016 bearer scopes do not grant private-document access. Any future document API requires separately approved scoped object access and validation.
