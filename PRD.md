# Product requirements

Status: baseline approved scope; detailed controls proposed.

## Functional requirements
- FR-01: Admin creates, disables and resets vendor and internal accounts. Vendor sees only own submissions. Verify cross-account access is denied.
- FR-02: Each submission represents one colour and contains a photo, quantity, price (INR), fabric, design, category, colour and lead time. Validate required fields, positive quantities and nonnegative prices server-side. Reject unsafe image files.
- FR-03: Purchasing users can approve, reject, hold or request alternative photos; record actor, timestamp and reason. Vendor sees own decision history. Alternatives link to original submission.
- FR-04: Approved products allow quantity allocations by showroom. Support centralized and direct showroom modes. Enforce total allocation <= available quantity transactionally.
- FR-05: Admin manages showroom master data, categories and roles. Initial showroom list: Kochi MG Road, Palarivattom, Thrissur, Kozhikode, Thiruvananthapuram, Mangalore.
- FR-06: Purchase orders and delivery tracking are proposed extensions; confirm detailed business rules before implementation.

## Nonfunctional requirements
- Mobile responsive, accessible interfaces; server-side authorization on every operation; CSRF protection, secure sessions, password hashing, rate limits, audit events and private image access.
- Docker Compose on Linux, default host port 3005, configurable; PostgreSQL not published externally; HTTPS via reverse proxy.
- Persistent storage, encrypted off-host backup policy, restore drill, health checks, migration and rollback plan.
- No production secrets or data in Git. CI must test requirements and build deployment images.

## Release acceptance
All approved functional requirements tested; security gates and install/update/restore smoke tests pass; no unresolved critical/high release blockers. Record evidence in roadmap.
