# Incremental architecture

Status: planned; no runtime implementation verified.

## Principles
Git main is the single source of truth. Use a modular Django monolith with server-rendered responsive pages, PostgreSQL when persistence is introduced, private filesystem image storage, and Docker Compose on Linux. Default host port 3005; HTTPS reverse proxy for production. Avoid separate services, frontend frameworks and queues until justified. Each change is small, independently testable and documented. Do not advance past a failed gate. Never commit secrets or operational data.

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

Add focused automated tests with each code change; introduce CI as soon as the first test exists. Split any step further if necessary. Purchase orders and delivery tracking require confirmed business rules before implementation. Do not expose early development builds to the public internet.

## Current next step
01 only. No database, login or procurement implementation until the landing page is verified. Steps 01–24 are architecture milestones mapped to the existing VP issue tracker, not claims of completion.
