# Jayalakshmi Vendor Portal

**Status: core workflow source present; production/release acceptance remains OPEN.**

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
`/mnt/storage/appdata/vendor.jayalakshmi.in`. Existing install.sh, update.sh and clean-install.sh plus database recovery helpers; standalone backup/restore and full recovery qualification remain open. PostgreSQL stores private normalized JPEG photos currently; HTTPS via Mailcow reverse proxy. See DEPLOYMENT.md for script contracts and release gates.

Do not deploy until the roadmap release gates are verified. The repository is public; keep operational data and secrets outside Git.

## Sourcing and procurement
[D002 module specification](docs/SOURCING-PROCUREMENT.md), [architecture](ARCHITECTURE.md), and [SRM implementation roadmap](IMPLEMENTATION-ROADMAP.md) define the integrated target. No second application or new CI. Select products independently per photo/colour; approve, allocate, negotiate, and then (only after separately approved commercial authorization) issue PO and track fulfilment. No source implementation or production readiness implied by D002 documentation.
