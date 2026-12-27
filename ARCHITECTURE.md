# Incremental architecture

Status: current source baseline reconciled at `765cb461a6db9cd417177cd3bc8284f8b3c1780e` (2026-12-25). Runtime and production acceptance remain open. See [current/target architecture](docs/ARCHITECTURE.md) for the approved SRM foundation.

## Principles
Git main is the single source of truth. Use a modular Django monolith with server-rendered responsive pages, PostgreSQL for persistent application data, role-protected image delivery (current photo bytes stored in the database; future storage changes require approval), and Docker Compose on Linux. Default host port 3005; HTTPS reverse proxy for production. Avoid separate services, frontend frameworks and queues until justified. Each change is small, independently testable and documented. Do not advance past a failed gate. Never commit secrets or operational data.

## Target modules
- core: configuration, health, shared layout
- accounts: authentication and role enforcement
- showrooms: showroom master
- vendors: vendor master and ownership
- catalog: product submissions and private images
- review: decisions and audit history
- procurement: allocation and later confirmed purchasing rules

Modules share one application and database; authorization is enforced server-side. Keep business rules in domain services and enforce integrity with database constraints and transactions. No cross-module direct writes bypassing domain rules.

## Incremental sequence
Each numbered item is a separate change, not a batch release. Record commit, test command, outcome and unresolved limitations in the roadmap. Mark VERIFIED only with objective evidence.

| Step | Change | Acceptance gate |
|---|---|---|
| 01 | Minimal Django project and landing page | GET / returns 200 and portal title; local test passes |
| 02 | Container image | Image builds and application starts |
| 03 | Compose configuration | Linux host port 3005 serves landing page |
| 04 | Health endpoint | Health request returns 200 when ready |
| 05 | Install script | Clean install works; port configurable and conflicts detected |
| 06 | Update script | Existing deployment updates safely; failure reported |
| 07 | PostgreSQL service | Private network, persistent data across restart |
| 08 | Database configuration and migrations | Migrations pass and health checks DB |
| 09 | Admin bootstrap | Secure initial account without committed credentials |
| 10 | Login/logout | Valid credentials accepted; invalid denied; CSRF tested |
| 11 | Role enforcement | Unauthorized access denied |
| 12 | Showroom master | Authorized CRUD and validation |
| 13 | Vendor master | Authorized CRUD and deactivation |
| 14 | Vendor login isolation | Vendor cannot access other vendors' data |
| 15 | Product metadata submission | Required fields and ownership validated |
| 16 | Private photo upload | Image type/size validation and access isolation |
| 17 | Purchasing review list | Authorized staff see submissions |
| 18 | Approval transition | Valid transition and audit event recorded |
| 19 | Reject/hold/alternative transitions | State rules and history verified |
| 20 | Showroom allocation | Transactional quantity limits and mode validation |
| 21 | Backup | Database and media backup verified |
| 22 | Restore | Recovery drill passes |
| 23 | Production HTTPS and hardening | Security checks pass |
| 24 | Release verification | Clean install/update/restore and approved PRD tests pass |

Add focused manual/local automated tests with each approved code change; automatic CI was explicitly removed by owner decision and must not be reintroduced unless separately approved. Split any step further if necessary. Purchase orders and delivery tracking require confirmed business rules before implementation. Do not expose early development builds to the public internet.

## Current next step
Steps 01–24 are historical incremental acceptance gates mapped to VP items, not the current implementation sequence or claims of completion. Current source includes Django account roles, `Master`, `VendorProfile`, `Product`, `Decision`, `Allocation`, `Notification`, `AuditEvent` and `LoginThrottle`; routes for existing workflows, product photos, reports and audit activity; no separate versioned business API was found. See the SRM tracker for proposed expansion, the reconciled PRD for objective scope, and the API/compliance/acceptance references. Proceed with one approved SRM item at a time. No production change or new feature authorized by this reconciliation.

## D002 integration architecture — proposed, 2026-12-26
Detailed business rules: [Product Sourcing & Procurement specification](docs/SOURCING-PROCUREMENT.md). Baseline pinned to `971b38ff2a7bbbdf9455a94c4d4403b2f6bcf130`. Remain a single Django/PostgreSQL deployment; do not rebuild in React/FastAPI or provision another domain, identity store or database. Retain current config/catalog routes and role-based portals; progressively extract shared domain services from views after approval, then call the same services from HTML and versioned JSON APIs. Keep photo DB storage until a measured, separately approved private-storage migration. Add bounded authorized thumbnails/streaming only with tests; avoid entire binary payloads in lists and use indexed pagination.

### Data boundaries and services (target, not migrations)
| Domain service | Existing -> proposed model/API boundary | Integrity and permissions |
|---|---|---|
| Identity/master | User/Group, VendorProfile, Master, Department, OrganizationalScope -> address/destination and entity relationships | existing IDs retained; capability plus per-object department/showroom policy; fail closed; no vendor crossover |
| Catalogue | Product -> SubmissionBatch/BatchRow, explicit submitted_at, product revision/display ref | one photo/one colour row; vendor derived from actor, valid master kind, unique idempotency per vendor and operation; draft private |
| Review | Decision -> review/alternative request events and optional BuyingBoard | lock Product, expected revision, permitted transitions; private internal notes separate from vendor feedback |
| Allocation | Allocation JSON -> versioned AllocationLine(showroom,qty,unit price snapshot), DeliveryGroup(mode,ship_to snapshot), DeliveryGroupLine(allocation line,qty) | normalized FK showroom/type/entity; validated group line sums, only approved product, no duplicate reservation, one confirmed active version; field-level disclosure by mode |
| Negotiation | OfferThread(product/requirement), OfferRevision(version,proposer,price,qty,lead days,date,expiry,terms), OfferResponse | immutable offers, unique open revision, actor must be counterparty; acceptance and allocation reconcile under lock |
| Purchase | PO/POVersion/POLine and approval/ack events, sequence and document snapshot | legal entity/vendor and compatible terms, unique number, approval limit, frozen snapshots; change via amendments only |
| Fulfilment | Shipment/ShipmentLine (PO line + delivery group), Receipt/ReceiptLine, QC/Discrepancy/Return | locks on PO line/group, cumulative bounded quantities, receiving scope vs real physical destination; central transfers distinct |
| Cross-cutting | existing Notification/AuditEvent -> procurement event/outbox and API idempotency/request log | audit actor/time/version/target/correlation, vendor projections; transactional event + persistent notification; retries exactly-once effects |
No new fields, app package paths or names are binding implementation choices yet. Prefer normalized data and explicit state machines; DB constraints for local invariants (unique keys, positive/nonnegative ints, decimal precision), transactional aggregate validations with consistent lock order; no generic model status edits from admin/API. Scope each queryset before retrieving or serializing; no hidden-field-only access controls. Use hashed scoped integration credentials, no unrestricted dynamic filters, key rotation, least privilege; signed outbox webhooks later. Avoid external calls while holding locks.

### Migration and deployment
Sequence: separately approved SRM foundation items incl. scope and shared services; add nullable compatible fields/tables; test legacy DB synthetic snapshot and idempotent backfill; validate JSON allocations against historical showroom IDs and totals, preserve malformed entries for manual reconciliation, never infer quantities or financial snapshots. Store original source record ID/revision; map central/direct unchanged, do not infer warehouse address, agreement, PO number, dispatch or receipt from legacy confirmation. Unknown timestamps/prices must be labeled unknown; no fabricated submitted_at. Verify row counts, foreign keys, quantity/value reconciliation, historic decisions, image hashes where applicable, access matrix; only then switch reads and writes; retire legacy JSON read only after evidence and approval. No destructive reset for upgrades. Back up and rehearse restore before schema changes; migration rollback means tested restore plus code rollback if incompatible, not automatic downgrade.

Capacity target future 25+ showrooms; validate batch/upload limits, DB photo growth/backup duration, paginated query performance and delivery/report workloads with synthetic data before setting SLAs. Perform dependency/security review, CSRF/session checks, conditional MFA per SRM-012, private photo/doc authorization, scoped reports, and PostgreSQL concurrency tests. Production remains existing `vendor.jayalakshmi.in`, configurable port default 3005, dedicated data and Compose project; follow JSPL-INFRA-STD-001 v1.1 (DNS, port, Mailcow gateway/reverse proxy, SAN/TLS; never hardcode public IP or touch unrelated proxy settings). Preserve current install/update/clean-install contracts; no CI reintroduced. See DEPLOYMENT.md. All implementation staged one approval per SRM item, test evidence before advancing, no production changes here.

## SRM-015 centralized audit architecture
One PostgreSQL audit ledger and serialized head, with canonical HMAC-SHA256 chain, append-only row triggers, transactional business writes, and a separate operator verifier. Existing account and login tables remain for compatibility. Access uses explicit audit_read and unrestricted organization scope or superuser, with the vendor boundary retained. See [audit trail](docs/AUDIT-TRAIL.md) for threat model, key management and external checkpoint requirement.

## SRM-016 API credential architecture
Dedicated APICredential table and bearer-only scope guard (no Django session login). Tokens contain a UUID and 256 random secret bits; digest verification uses constant-time comparison. Superuser issuance/revocation requires recent MFA and password confirmation, transactional audit, and explicit allowlisted scopes. Identity and service-status endpoints only; no business resource APIs. Re-evaluate internal owner and organization on every request. See [API credentials](docs/API-CREDENTIALS.md).

## SRM-017 private document architecture
Vendor-owned normalized PDF/JPEG bytes in PostgreSQL with immutable rows, SHA-256 integrity and explicit access control; separate upload/list/download endpoints do not expose media publicly. A resource-limited child process rasterizes PDF and re-encodes images, without the application secret environment. Only active vendor owners upload; explicit document-read capability plus unrestricted organizational scope or active superuser permits internal read. Audit before download and atomically with upload; per-vendor quotas serialized under vendor row lock. See [Private documents](docs/PRIVATE-DOCUMENTS.md).

## SRM-018 incident management architecture
Restricted SecurityIncident snapshot plus append-only IncidentEvent timeline. Case version and row lock serialize assignment, severity, escalation, state changes, evidence/custody and deadline records; central audit commits with mutations, excluding sensitive narrative and evidence locators. Authorization uses explicit reader and manager capabilities with unrestricted organizational scope; state transitions are limited to current officer or superuser. See [Security incidents](docs/SECURITY-INCIDENTS.md).

## SRM-019 controlled authorization changes
ApprovalRequest stores immutable operation/proposal/baseline, maker, assigned checker and 24-hour expiration. PostgreSQL transaction advisory serialization and row locks protect exact snapshot validation and single terminal decision; ApprovalEvent append-only history and central audit share execution transaction. Existing role permission, membership and scope routes submit only; approved execution is allowlisted. See [Maker-checker](docs/MAKER-CHECKER.md).

## SRM-020 session inventory and revocation
PortalSession UUID bound to keyed digest of current server-side Django session key/auth hash and MFA version; SessionControl per-user transaction lock serializes registration/adoption and revocation, with reject_legacy tombstone after bulk. Registry middleware after existing deadline/MFA and before password-change authorization checks each protected authenticated request. Self password and MFA key rotations rebind current record; password reset/disable/admin MFA reset revoke target's sessions. Audit lifecycle transactions without raw session key. See [Active sessions](docs/ACTIVE-SESSIONS.md).

## SRM-021 vendor lifecycle
Account creation is a single transaction linking the Django user, Vendor group, password-change marker, protected one-to-one VendorProfile, notification and audit. The account management routes serialize mutations using a user row lock; suspension and activation are explicit idempotent commands, and profile editing does not accept owner or active fields. Password reset shares one implementation with the existing MFA/identity gate. Sign-in and MFA-ticket use require an active vendor profile. Migration 0022 reconciles mismatched flags and missing profiles conservatively without deleting identities or business records. See [Vendor lifecycle](docs/VENDOR-LIFECYCLE.md).

## SRM-022 vendor codes
`VendorProfile.vendor_code` is a PostgreSQL stored generated unique column derived from its existing immutable positive BigAutoField identity, formatted as `VND-` plus at least eight decimal digits. The database allocates concurrent identities and derives the code on every insert; no application-side max-plus-one or manual assignment. Migration 0023 backfills the generated column for existing records, advances a stale identity sequence only forward, and aborts on invalid legacy IDs. A database trigger rejects vendor PK/owner changes and deletion, preserving code assignment and history. Business-name report rows are grouped by code and name, not name alone. See [Vendor codes](docs/VENDOR-CODES.md).
