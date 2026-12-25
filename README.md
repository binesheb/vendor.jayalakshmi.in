# Jayalakshmi Vendor Portal

**Status: specification baseline; not deployable.**

This repository is the single source of truth for requirements, architecture, application code, database migrations, deployment, security controls and verification. All changes target `main`. Never commit production credentials, vendor data or product images.

## Approved scope
- Vendors authenticate and submit one product per colour, with photograph, available quantity, vendor price, fabric, design, category, colour and lead time.
- Purchasing staff approve, reject, hold or request alternatives. Approved products support showroom quantity allocations and centralized or direct showroom procurement.
- Linux deployment using Docker Compose, configurable host port defaulting to 3005, domain vendor.jayalakshmi.in.

## Canonical records
- `PRD.md`: functional requirements and acceptance criteria.
- `IMPLEMENTATION-ROADMAP.md`: implementation and verification tracker.
- Future application code, migrations, automated tests and operational scripts must implement these records. Changes to requirements must update the relevant documentation and tests in the same change.

## Deployment target
`/mnt/storage/appdata/vendor.jayalakshmi.in`. Planned scripts: install.sh, update.sh, backup.sh, restore.sh. PostgreSQL and persistent private image storage; HTTPS reverse proxy. These are design decisions, not implemented capabilities.

Do not deploy until the roadmap release gates are verified. The repository is public; keep operational data and secrets outside Git.
