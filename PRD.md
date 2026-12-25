# Product requirements

Status: baseline approved scope; detailed controls proposed.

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
