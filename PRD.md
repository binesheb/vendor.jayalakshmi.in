# Product requirements

Status: approved FR-01–10 baseline and SRM documentation foundation. Source implementation present for core workflows; current production and manual/runtime acceptance remain open. Proposed extensions are not automatically approved.

## Functional requirements
- FR-01: Admin creates vendor account and business profile atomically, active by default, and manages profile, access and password reset in one interface. First login requires password change. Existing disabled vendors remain disabled until explicit action. Admin manages internal accounts. Vendor sees only own submissions. Verify cross-account access is denied.
- FR-02: Each submission represents one colour and contains a photo, quantity, price (INR), fabric, design, category, colour and lead time. Validate required fields, positive quantities and nonnegative prices server-side. Reject unsafe image files.
- FR-03: Purchasing users can approve, reject, hold or request alternative photos; record actor, timestamp and reason. Vendor sees own decision history. Alternatives link to original submission.
- FR-04: Approved products allow quantity allocations by showroom. Support centralized and direct showroom modes. Enforce total allocation <= available quantity transactionally.
- FR-05: Admin manages showroom master data, categories and roles. Initial showroom list: Kochi MG Road, Palarivattom, Thrissur, Kozhikode, Thiruvananthapuram, Mangalore.
- FR-06: Purchase orders and delivery tracking are proposed extensions; confirm detailed business rules before implementation.

## Nonfunctional requirements
- Mobile responsive, accessible interfaces; server-side authorization on every operation; CSRF protection, secure sessions, password hashing, rate limits, audit events and private image access.
- Docker Compose on Linux, default host port 3005, configurable; PostgreSQL not published externally; HTTPS via reverse proxy.
- Persistent storage, encrypted off-host backup policy, restore drill, health checks, migration and rollback plan.
- No production secrets or data in Git. Manual/local automated tests must verify requirements and deployment images; no automatic CI by owner decision.

## Release acceptance
All approved functional requirements tested; security gates and install/update/restore smoke tests pass; no unresolved critical/high release blockers. Record evidence in roadmap.

## Mobile-first vendor experience (approved direction, 2026-12-25)
- FR-07: All vendor workflows must work on Android Chrome and iOS Safari without a desktop or native app. Design for 320–430 CSS px widths, no horizontal scrolling, accessible labels, visible focus and minimum 44 CSS px primary touch targets. Desktop purchasing views remain responsive.
- FR-08: Support camera capture and gallery selection, preview, replace, upload progress, retry and clear validation errors. Preserve form fields on recoverable upload errors. Validate file content and size server-side, normalize orientation and remove EXIF metadata. Current implemented image limit 12 MB; support JPEG/PNG/WebP and explicitly handle unsupported HEIC with guidance or conversion.
- FR-09: Support private server-side drafts and duplicate product details for another colour, requiring a distinct photograph and colour confirmation. Never duplicate an existing submission silently. Prevent duplicate submission on retries. Numeric fields use appropriate mobile keyboards.
- FR-10: Mobile vendor dashboard shows own submission status, decision history and alternative-photo requests. Provide persistent navigation and prominent add-product action. Do not expose other vendors' data.
- Mobile acceptance: test complete login, draft, camera/gallery upload, retry on interrupted network, repeated colour submission and status review at 320, 360, 390 and 430 CSS px; verify on physical Android and iPhone before production release. No native app required. Offline submission and push notifications are optional future scope, not release promises.

## Enterprise SRM target — Decision 001
The existing FR-01–10 baseline remains approved. The 193-item SRM tracker defines proposed expansion across governance, security, vendor lifecycle, catalogue, sourcing, purchase orders, allocation, delivery/quality, finance, API, reporting and operations. Only SRM-001–008 documentation is approved now. Each later module requires separate approval. UI and API share business rules; authorized push/pull coverage is mandatory for each applicable module. Reports and dashboards must reconcile to source transactions. Compliance applicability and effective dates require finance/legal validation. Current implementation and target are distinct; production acceptance pending.

## Foundation references
- [ARCHITECTURE](docs/ARCHITECTURE.md)
- [COMPLIANCE](docs/COMPLIANCE.md)
- [API-STANDARD](docs/API-STANDARD.md)
- [DATA-DICTIONARY](docs/DATA-DICTIONARY.md)
- [PERMISSIONS](docs/PERMISSIONS.md)
- [REPORTING](docs/REPORTING.md)
- [ACCEPTANCE-TESTS](docs/ACCEPTANCE-TESTS.md)
- [DECISION-REGISTER](docs/DECISION-REGISTER.md)
- [193-item tracker](IMPLEMENTATION-ROADMAP.md)

Comparable feature references: JOOR visual assortment planning (https://www.joor.com/visual-assortment-planning), SAP Ariba procure-to-pay (https://www.sap.com/india/products/spend-management/procure-to-pay.html). Adopt functional concepts, not proprietary assets. Additional competitor and legal research pending.


## Source-reconciled baseline (PDS-001 / SRM-001, 2026-12-25)

Reviewed exact source commit `765cb461a6db9cd417177cd3bc8284f8b3c1780e`. The approved requirements above remain authoritative; this is documentation evidence, not a release or new feature approval. Current source: unified account/vendor creation and management, master records, colour-specific submission and private photo access, purchasing decisions and alternatives, showroom allocations, notification inbox, summary reports with CSV, and an administrative audit view. Django models/migrations 0001–0010 are present. Production state and current manual test results have not been independently established.

- Current photo implementation stores normalized JPEG bytes in PostgreSQL (`Product.photo`), not filesystem storage; server-side limit 12 MB and 25 megapixels for JPEG/PNG/WebP. Physical camera/gallery/retry/duplicate-colour acceptance remains open (FR-07–10).
- FR-02 price discrepancy: the PRD says nonnegative but `Product.price` currently has minimum INR 0.01. Resolve the business rule separately; no behavior changed by this documentation.
- UI routes currently expose role-based server-rendered workflows, not a documented `/api/v1/` business API. API coverage remains proposed, gated one module at a time; see [API standard](docs/API-STANDARD.md) and SRM-137–156.
- Existing reports use product creation date and current price in some showroom calculations; correct cohort, timestamp and snapshot reconciliation remains VP-018 / SRM reporting work. Do not call current metrics financially authoritative without evidence.
- Keep VP-012 Visual Buying Board approved for roadmap only; PO/delivery/finance and broader 193-item SRM expansion require separate approval. No duplicate feature IDs.
- Manual/local verification, no automatic CI. Apply [JSPL-INFRA-STD-001 v1.1](https://github.com/binesheb/shield/blob/main/docs/jspl-subdomain-standard.md), [compliance register](docs/COMPLIANCE.md) and [acceptance tests](docs/ACCEPTANCE-TESTS.md) to each approved change. Legal applicability, production approval and operating evidence remain open.

## Decision D002 — integrated sourcing and procurement (2026-12-26)
Owner authorized extending the existing vendor portal and preparing PRD, architecture and roadmap before code changes. [Product Sourcing & Procurement specification](docs/SOURCING-PROCUREMENT.md) governs the detailed target. One photo/colour = one product; mandatory photo, available quantity, vendor price, fabric, design, category, colour name and lead time. Four decision actions remain. Approved products support showroom-wise quantities; central consolidated, central showroom-wise packing, direct showroom and mixed delivery are target modes. Negotiation and dispatch tracking are confirmed scope directions, not implemented. PO, receiving/QC, commercial authority and finance rules remain separately approved detailed stages. Selection and confirmed allocation are not purchase orders. No new portal, duplicate authentication, or duplicate SRM IDs. SRM-054 multi-photo-per-product is on hold unless the owner explicitly changes the one-photo policy; bulk submission (SRM-059), thumbnails, HEIC guidance, duplicate checks and camera/gallery are independent of that extension. Source inspection refreshed at `971b38ff2a7bbbdf9455a94c4d4403b2f6bcf130`: RBAC, scope and isolation source present; no passing runtime evidence for SRM-009–011; current scope checks deny restricted users on global workflows. SRM-012 is separately governed. See roadmap for sequenced acceptance gates; no code, migrations, CI or production action authorized here.

## SRM-013 approved password/session extension
Configurable minimum password length, bounded historical reuse checks for change/reset and idle/absolute session deadlines; current sessions and pending password-bound MFA tickets invalidated on credential reset, except initiating session on authenticated self-change. Privileged-assisted reset requires verified recent MFA, password confirmation and independent identity verification. Existing accounts remain intact; history starts on first credential change. See [password and session security](docs/PASSWORD-SESSION-SECURITY.md). No public registration or email recovery introduced.

## SRM-014 approved login abuse protection
Shared sign-in flow enforces atomic account and client-network admission budgets before password verification, generic retry responses and scoped pseudonymous security events. Unverified forwarding headers cannot alter client buckets. Existing MFA/password-change protection retained. Refer to [Login abuse protection](docs/LOGIN-ABUSE.md) for defaults, validation, acceptance and operational prerequisites.

## SRM-015 approved centralized audit trail
Maintain a permission-gated, append-only security and business activity ledger. Record actor (or pseudonymous login identity), event/outcome, target, UTC time and selected structured non-secret context for account, role, scope, MFA, login, master, submission, decision and allocation activity. Preserve existing history and detect ledger changes, gaps and truncation using an HMAC chain and independent checkpoints. See [Audit trail](docs/AUDIT-TRAIL.md) for access, historical coverage, retention and integrity limitations.

## SRM-016 approved API credential foundation
Authorized superusers with recent MFA and password confirmation issue and revoke expiring, individually scoped bearer credentials for eligible internal account owners. Random 256-bit secrets are displayed once and stored only as digests; never return secrets in listing or audit. Enforce HTTPS, current owner eligibility, expiration, revocation and explicit endpoint scope. Identity and service-status endpoints prove enforcement; business APIs remain separate approvals. See [API credentials](docs/API-CREDENTIALS.md).

## SRM-017 approved private document foundation
Active vendors upload and retrieve their own private document copies. Authorized internal readers require explicit document read RBAC plus unrestricted organization scope (or active superuser); no automatic Purchase grant. Accept bounded PDF, JPEG and PNG only; store normalized passive copies in PostgreSQL, not public media. Use authenticated HTTPS attachment download, integrity checks, quotas and audit of upload/list/download authorization. Document verification, expiry, agreements and preservation of digitally signed originals remain separately governed. See [Private documents](docs/PRIVATE-DOCUMENTS.md).

## SRM-018 approved security incident register
Restricted internal case register: severity classification, responsible officer assignment and handoff, configurable response targets with overdue indication, explicit investigation/containment/recovery/closure/reopen transitions, escalation history, evidence references and custody tracking, externally reviewed deadline and completion records. Authorize reader/manager separately via RBAC and unrestricted organizational scope; vendors excluded. Mutations audited atomically with immutable case history. No automatic detection, regulator notices or legal deadline determination; evidence files remain in authorized external custody. See [Security incidents](docs/SECURITY-INCIDENTS.md).

## SRM-019 approved maker-checker foundation
Protect creation/replacement of custom portal role permissions, grant/revoke of custom role membership, and replacement of organizational scope assignments. These existing admin routes create expiring immutable proposals instead of immediately applying the change. A distinct assigned active superuser with current recent MFA/password confirms the exact proposal; reject/cancel and stale/expired requests do not execute. Transactionally execute once with immutable history and central audit. Other security/business operations retain existing controls until individually integrated. See [Maker-checker](docs/MAKER-CHECKER.md).

## SRM-020 approved active session/device management
Authenticated self-service lists tracked device sessions with approximate browser/OS, first/last activity and deadlines; revoke individual sessions (including current) or all others. Active superusers can list/revoke eligible nonstaff/non-superuser accounts with recent MFA/password confirmation for mutations. Server-side registry denies revoked sessions on subsequent protected requests independently of cookie deletion; retain existing idle/absolute, password and MFA enforcement. Register only after completed authentication, preserve current identity across authorized rotations, adopt eligible legacy sessions on first protected request and deny unseen legacy sessions after bulk revocation. Audit lifecycle without raw session secrets or device fingerprinting. See [Active sessions](docs/ACTIVE-SESSIONS.md).

## SRM-021 unified vendor profile and account lifecycle
Superusers create a vendor identity and its required business profile atomically; new accounts are active with a temporary password and mandatory first-login password change. One account page supports editing business/contact/supply-mode details, explicit suspension and activation, and an identity-verified password reset. Suspension blocks sign-in, invalidates credentials and revokes sessions; activation requires a complete profile and usable password, and requires password change. Profile edits and password resets never activate suspended identities. Existing vendor IDs, product records, decisions, allocations and document ownership are preserved. Conflicting roles and missing or inactive profiles fail closed for vendor sign-in. See [Vendor lifecycle](docs/VENDOR-LIFECYCLE.md).

## SRM-022 permanent vendor identification
Every vendor profile receives a unique, permanent company-wide vendor code in the form `VND-00000001` (minimum eight decimal digits, extending without truncation). Codes are generated automatically and retained through edits, suspension, password reset, activation and historical procurement. Existing profiles receive codes without ownership changes. Authorized administrators and reviewers see codes alongside business names, vendors see only their own code, and vendor reports distinguish same-name businesses. Codes are read-only and are not credentials or authorization tokens. Issued vendor profiles cannot be deleted or reassigned through normal database writes; suspend rather than delete. See [Vendor codes](docs/VENDOR-CODES.md).
