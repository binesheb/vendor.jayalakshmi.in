# Implementation and verification tracker

All entries OPEN unless objective evidence is recorded. No release authorized.

| ID | Severity | Evidence / gap | Remediation | Dependencies | Acceptance criteria | Status | Verification / reviewer / date | Residual risk |
|---|---|---|---|---|---|---|---|---|
| VP-001 | High | Account, profile, auth/roles and migrations present | Verify unified account workflow, cross-role and cross-vendor denial | PRD FR-01 | Manual FR-01 and negative permission tests | IN PROGRESS | Source baseline below; earlier CI historical only | Unauthorized access |
| VP-002 | High | Product form, private photo routes and validation present | Verify source, price-rule discrepancy, drafts/submit and private uploads | VP-001 | FR-02 and negative upload/ownership tests | IN PROGRESS | Source baseline below | Data exposure |
| VP-003 | High | Decision and alternative workflow source exists | Verify ownership, transitions, history and concurrent changes | VP-002 | FR-03 tests pass | IN PROGRESS | Source baseline below | Untraceable decisions |
| VP-004 | High | Showroom masters and allocation source/partial DB constraints present | Qualify quantity invariants, data integrity and permissions | VP-003 | FR-04/05 concurrency and permissions tests pass | IN PROGRESS | Source baseline below; VP-017 remains open | Over-allocation |
| VP-005 | High | Compose, install/update/clean-install and health source present; owner reported deployed portal | Verify exact current revision, isolated lifecycle and JSPL infrastructure gates | VP-001 | Clean Linux install, preserving update, health and recovery verified | IN PROGRESS | Historical operator report and mocked reset evidence below | Downtime |
| VP-006 | High | No recovery | Backup/restore scripts and off-host policy | VP-005 | Restore drill passes | OPEN | None | Data loss |
| VP-007 | High | No security verification | Threat model, dependency scanning, RBAC/CSRF tests, secret checks | VP-001–006 | No unresolved high/critical release blockers | OPEN | None | Compromise |
| VP-008 | High | Automatic CI removed at owner request; local test source retained | Run manual/local test, migration checks, container build and smoke at exact revision where approved | VP-001–005 | Recorded commands, exact SHA, outcomes and limitations; no mandatory CI | IN PROGRESS | Historical CI only; current manual evidence pending | Regression |
| VP-009 | Medium | Public repository | Confirm visibility with owner; never store sensitive data | Owner decision | Visibility reviewed and secret scan passes | OPEN | None | Source exposure |
| VP-010 | Medium | Procurement rules incomplete | Confirm PO and delivery requirements | Business decision | Approved specification and tests | OPEN | None | Workflow mismatch |

Owner: unassigned unless explicitly designated. Use stable IDs, append dated evidence and reviewer identity; VERIFIED requires objective passing evidence. Keep PRD, code, migrations, tests and deployment documentation synchronized in each change.

## Foundation evidence — 2026-12-25
Operator reported successful Docker image build, network creation and healthy web container on port 3005. install.sh foundation smoke test passed on JSPL Linux server. Independent endpoint and CI checks remain pending. clean-install.sh and update.sh committed; operator reported resolving duplicate nested clone, but successful update health output not supplied. VP-005 remains OPEN for database-aware deployment.

## Approved administrator milestone
Initial account admin/admin, mandatory password change before dashboard access, Django password hashing, PostgreSQL persistence, logout and secure sessions. Bootstrap only on fresh database; updates must never reset passwords. Keep public access disabled until default credentials changed. Implement and test database-aware install, clean-install, update and recovery before release. Historical foundation status; authentication and unified account management source now exists. VP-001 retains runtime acceptance gates.

## Mobile-first release gate — 2026-12-25
VP-011 | High | Vendor mobile-oriented forms, image upload and drafts exist; all FR-07–10 acceptance not established | Verify/complete PRD FR-07–10, camera/gallery, drafts, retry, colour duplication and responsive navigation | Dependencies VP-001–003 | All PRD mobile acceptance tests and physical Android/iPhone checks pass | OPEN | Specification committed; implementation and verification pending; owner unassigned | Residual risk: failed submissions and mobile usability barriers.


## Deployment lifecycle audit — 2026-12-25

VP-005 deployment audit: install/update now check curl/OpenSSL/Python prerequisites before side effects; DEPLOYMENT.md now reflects non-destructive clean-install.sh and actual implementation. Status OPEN: exercise fresh install, preserving update, health and off-host restore in isolation; Mailcow and database password reconciliation still need operator qualification.

Verification, 2026-12-25: Exact code commit 1356ed9c3ebf303829ca9f2e9574627088559ce5: all seven shell files passed bash -n. Foundation CI #60 (https://github.com/binesheb/vendor.jayalakshmi.in/actions/runs/51782267692) failed before its shell check on Django contenttypes settings and health SimpleTestCase database access; the identical errors already occurred on baseline #56. No app/theme changes; VP-005 remains OPEN for full acceptance.

## Approved feature — VP-012: Visual Buying Board

**Decision:** APPROVED by Binesh, 2026-12-25 (feature proposal FP-001). Roadmap approval only; implementation and deployment are not yet authorized. **Priority:** Medium, product enhancement after the catalog and purchasing permission foundation. **Status:** PLANNED. Owner: unassigned. Effort: moderate.

**Where and who:** Purchase dashboard; authorised purchasing staff/managers only. Add a private named shortlist for comparing submitted products across vendors before approval or allocation. The existing review queue currently filters by status/vendor/category and reviews products individually; the board complements rather than replaces it.

**How:** Add submitted product cards from the review queue to a named board, remove/reorder selections, compare photos, fabric, colour, price, available quantity and lead time, and display an estimated buying value and category/colour mix. Clearly label any estimate as non-binding. Preserve the current approved UI style and each product's distinct colour/photo identity. Board actions must never automatically approve, reject, reserve stock, allocate quantities, place an order or alter existing product/decision state.

**Why / comparable evidence:** [JOOR Visual Assortment](https://www.joor.com/visual-assortment-planning) and [NuORDER Assortments](https://www.nuorder.com/assortments/) demonstrate visual buying and assortment comparison features. An internal board can reduce repetitive product review and help purchasers spot overlapping styles or gaps before making decisions. Expected impact: faster comparison and improved range planning; no savings or performance improvements claimed without measurement.

**Dependencies:** VP-001, VP-002, VP-003 (verified vendor/purchasing access, catalog, and decision workflow); approved PRD extension, authorization and board-access rules, data model/migration, and tests at implementation stage. No changes to procurement approval or stock/PO logic in this milestone.

**Acceptance criteria:**
- Authorised purchasing staff can create, rename, edit, reorder and remove a board's selected submitted products; products remain unique on a board and retain current catalogue data.
- Board shows photo, vendor, fabric, colour, price, quantity, lead time, category/colour mix, and accurate estimated INR totals (explicit basis for quantity and cost); handle unavailable/changed products without silently using stale values.
- Vendor/unauthorised accounts cannot access board pages, mutations or underlying private photos; use server-side authorization, CSRF, private image access and negative authorization tests.
- Creating/editing boards causes no status, stock, allocation, PO or decision-history change; test these invariants and concurrent edits.
- Keep responsive existing theme; validate desktop and mobile usability, compare workflow against existing review queue; record exact code SHA and passing tests before marking VERIFIED.

**Verification:** Approval recorded; no feature implementation/test/deployment to date. Residual risk: board visibility, stale prices/stock and misleading estimated cost; address with permission tests and clearly marked current data/estimates. 


## VP-005 clean-install contract correction — 2026-12-25
Owner clarified clean install is a genuinely fresh installation with no prior-application backup. The previous non-destructive delegate-to-update contract is superseded: validate project/path/config and dedicated local resources, require exact typed destructive confirmation, erase only the app's validated containers, data volume, project network and `.env`, then use the normal first-install setup. No application backup, no Git or existing backup deletion, no change to the preserving update/recovery contracts or shared Mailcow proxy protection. Acceptance: inert tests verify no-existing-state fresh setup, cancel, exact scope, no backup, failure and ambiguous/orphan state gates; verify against exact CI and require independently authorized disposable Compose qualification before marking VP-005 VERIFIED. Status FIXED—UNVERIFIED for clean-install source; production lifecycle remains OPEN. No live data erased.

Verification update (2026-12-25): exact code commit `2482bbb01d310ce4d65088a16b41dbb8e2d83800`, [Foundation CI #123](https://github.com/binesheb/vendor.jayalakshmi.in/actions/runs/51784996016), Bash syntax plus all six inert clean-install tests passed (0.009s); subsequent Django test step failed with the existing contenttypes/health-test errors. No real Docker operations were executed. Clean-install guard behavior is verified within mocked scope; VP-005 remains OPEN for isolated Compose and production qualification. Use the actual current main at subsequent implementation; normal update, recovery and prior backups remain intact. Reviewer: automated maintenance.

## Phase 11 production readiness — 2026-12-25

Owner approval received. Phases 02–10 source exists for account management, masters, products, review, alternatives, allocations, notifications and reports. Earlier OPEN entries describing absent source are historical; implementation is present but runtime acceptance remains OPEN. No production release authorized by this entry.

| ID | Severity | Evidence and remediation | Acceptance / dependencies | Status | Residual risk |
|---|---|---|---|---|---|
| VP-013 | High | CI previously ran stateless settings; now enables accounts with disposable PostgreSQL and migration checks | Green exact main SHA, all tests and image build | FIXED-UNVERIFIED | CI regression |
| VP-014 | High | Notification role link and allocation action validation corrected; negative authorization tests added | Passing regression tests, concurrency and ownership tests | FIXED-UNVERIFIED | Unauthorized access |
| VP-015 | High | Administrative history is notification-based, lacks durable actor and tamper resistance | Append-only audit events, independent integrity verification | OPEN | Audit alteration |
| VP-016 | High | Login throttling uses session storage; replace with dedicated bounded throttle storage | PostgreSQL concurrent and abuse tests | OPEN | Account denial of service |
| VP-017 | High | Allocation confirmed uniqueness and quantity invariants need database constraints | Migration and concurrent transaction tests | OPEN | Duplicate allocations |
| VP-018 | Medium | Reports use creation rather than submission timestamp, tables rather than charts | Explicit submission timestamp, accurate cohort tests, responsive charts | OPEN | Misleading metrics |
| VP-019 | High | Real install/update/clean-install/restore and physical mobile tests not yet evidenced | Disposable lifecycle and operator live acceptance, Android/iPhone | OPEN | Deployment failure |

Verification evidence: GitHub source commits through cb6f9f8338aa017ce7e6541d43803a127939013a succeeded. Runtime CI result not yet established. Reviewer: assistant source inspection; owner unassigned. No live data modified. VP-012 remains planned, not implemented.

### Phase 11 verification update
2026-12-25: Foundation CI #142 (https://github.com/binesheb/vendor.jayalakshmi.in/actions/runs/51786207775) completed successfully on b56f0411ff453a255a2f26053d6f3e6da275eb83. VP-013 VERIFIED for that SHA. VP-016 dedicated throttle storage and VP-017 partial allocation constraints implemented in migrations 0007–0008; targeted abuse/concurrency and quantity consistency tests remain OPEN. VP-015, VP-018 and VP-019 remain OPEN. No production deployment or destructive operation performed.

### Standard textile masters — 2026-12-25
Approved and implemented: 40 fabrics, 50 designs, 96 colours; migration 0010 preserves existing names, codes and activation status. Search inputs and selected colour swatch added. CI #156 passed on c5f6b917b1af91235ab11c0ec322a11afd753880 (https://github.com/binesheb/vendor.jayalakshmi.in/actions/runs/51789296184). Production migration and mobile browser acceptance remain pending. Design remains single-select; special colour gradients not implemented.

### Unified vendor management
Account and profile creation atomic, active by default; inline profile edit/reset, synchronized toggles, legacy profile routes redirect, product history links. Existing disabled records preserved until explicit administrator action. Source implementation through 27d71b8557e17a483919e39e207dd65efa2cfdba. Automatic Foundation CI removed by owner approval at 4a74d638d7222092d30cbd6152678f2ba0ef7cc1; retain manual tests. Runtime and mobile acceptance OPEN. Existing accounts without profiles require real business details from administrator.


## SRM expansion — Decision 001 approved
Only SRM-001–008 documentation authorized. Remaining items require separate approval. Existing VP evidence retained; no automatic CI. Owner unassigned unless explicitly designated. For each item record severity, implementation evidence, reviewer/date and residual risk before verification; no status implies production acceptance.

### A
| ID | Requirement | Status | Dependency | Acceptance evidence required |
|---|---|---|---|---|
| SRM-001 | Reconcile PRD | DOCUMENTATION UPDATED; REVIEW PENDING | Owner approval | Source-trace and approved-scope reconciliation below; owner acceptance and separate runtime evidence |
| SRM-002 | Implementation tracker | DOCUMENTATION IN PROGRESS | Owner approval | Reviewed document and owner acceptance |
| SRM-003 | Indian compliance register | DOCUMENTATION IN PROGRESS | Owner approval | Reviewed document and owner acceptance |
| SRM-004 | Data dictionary | DOCUMENTATION IN PROGRESS | Owner approval | Reviewed document and owner acceptance |
| SRM-005 | Central business rules | DOCUMENTATION IN PROGRESS | Owner approval | Reviewed document and owner acceptance |
| SRM-006 | Company and showroom hierarchy | DOCUMENTATION IN PROGRESS | Owner approval | Reviewed document and owner acceptance |
| SRM-007 | Financial year and numbering | DOCUMENTATION IN PROGRESS | Owner approval | Reviewed document and owner acceptance |
| SRM-008 | System configuration | DOCUMENTATION IN PROGRESS | Owner approval | Reviewed document and owner acceptance |

### B
| ID | Requirement | Status | Dependency | Acceptance evidence required |
|---|---|---|---|---|
| SRM-009 | Granular RBAC | FIXED-UNVERIFIED | Approved specification; foundation and relevant security controls | Demonstrate granular rbac with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-010 | Showroom and department restrictions | PARTIAL-UNVERIFIED | Approved specification; foundation and relevant security controls | Demonstrate showroom and department restrictions with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-011 | Vendor isolation | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate vendor isolation with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-012 | MFA and passkeys | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate mfa and passkeys with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-013 | Password and sessions | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate password and sessions with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-014 | Login abuse protection | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate login abuse protection with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-015 | Audit trail | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate audit trail with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-016 | API credentials | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate api credentials with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-017 | Private documents | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate private documents with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-018 | Incident management | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate incident management with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-019 | Maker checker | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate maker checker with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-020 | Active sessions | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate active sessions with authorized workflow, negative access tests where applicable, and recorded manual evidence |

### C
| ID | Requirement | Status | Dependency | Acceptance evidence required |
|---|---|---|---|---|
| SRM-021 | Unified vendor profile | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate unified vendor profile with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-022 | Vendor codes | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate vendor codes with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-023 | Multiple contacts | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate multiple contacts with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-024 | Multiple addresses | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate multiple addresses with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-025 | GST registration | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate gst registration with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-026 | PAN and tax | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate pan and tax with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-027 | MSME Udyam | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate msme udyam with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-028 | Bank accounts | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate bank accounts with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-029 | Document verification | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate document verification with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-030 | Expiry reminders | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate expiry reminders with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-031 | Payment terms | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate payment terms with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-032 | Agreements | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate agreements with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-033 | Category specialization | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate category specialization with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-034 | Vendor classification | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate vendor classification with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-035 | Scorecard | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate scorecard with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-036 | Suspension | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate suspension with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-037 | Activity timeline | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate activity timeline with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-038 | Duplicate detection | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate duplicate detection with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-039 | Bulk import export | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate bulk import export with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-040 | Self service changes | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate self service changes with authorized workflow, negative access tests where applicable, and recorded manual evidence |

### D
| ID | Requirement | Status | Dependency | Acceptance evidence required |
|---|---|---|---|---|
| SRM-041 | Category hierarchy | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate category hierarchy with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-042 | Fabric composition | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate fabric composition with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-043 | Multiple design attributes | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate multiple design attributes with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-044 | Colour families | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate colour families with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-045 | Sizes | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate sizes with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-046 | Brands and collections | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate brands and collections with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-047 | HSN | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate hsn with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-048 | Units | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate units with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-049 | Product reference | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate product reference with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-050 | Vendor SKU | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate vendor sku with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-051 | MOQ | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate moq with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-052 | Price slabs | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate price slabs with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-053 | Availability validity | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate availability validity with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-054 | Multiple images | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate multiple images with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-055 | Secure thumbnails | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate secure thumbnails with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-056 | HEIC | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate heic with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-057 | Duplicate detection | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate duplicate detection with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-058 | Version history | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate version history with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-059 | Bulk submissions | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate bulk submissions with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-060 | Camera gallery | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate camera gallery with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-061 | Upload retry drafts | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate upload retry drafts with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-062 | Search filters | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate search filters with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-063 | Duplicate for colour | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate duplicate for colour with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-064 | Seasonal catalogues | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate seasonal catalogues with authorized workflow, negative access tests where applicable, and recorded manual evidence |

### E
| ID | Requirement | Status | Dependency | Acceptance evidence required |
|---|---|---|---|---|
| SRM-065 | Visual buying board | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate visual buying board with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-066 | Side by side comparison | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate side by side comparison with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-067 | Price comparison | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate price comparison with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-068 | Shortlist | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate shortlist with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-069 | Collaboration | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate collaboration with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-070 | Negotiation | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate negotiation with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-071 | RFQ | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate rfq with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-072 | Quotation comparison | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate quotation comparison with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-073 | Multilevel approvals | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate multilevel approvals with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-074 | Approval limits | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate approval limits with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-075 | Budgets | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate budgets with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-076 | Budget utilization | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate budget utilization with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-077 | Approval turnaround | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate approval turnaround with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-078 | Alternatives | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate alternatives with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-079 | Samples | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate samples with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-080 | Decision history | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate decision history with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-081 | Bulk decisions | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate bulk decisions with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-082 | Reorder | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate reorder with authorized workflow, negative access tests where applicable, and recorded manual evidence |

### F
| ID | Requirement | Status | Dependency | Acceptance evidence required |
|---|---|---|---|---|
| SRM-083 | Requisitions | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate requisitions with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-084 | Purchase orders | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate purchase orders with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-085 | PO approval | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate po approval with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-086 | PO numbering | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate po numbering with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-087 | PDF PO | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate pdf po with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-088 | Acknowledgement | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate acknowledgement with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-089 | Amendments | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate amendments with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-090 | Partial acceptance | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate partial acceptance with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-091 | Cancellation | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate cancellation with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-092 | Open PO monitoring | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate open po monitoring with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-093 | Rate agreements | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate rate agreements with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-094 | Closure | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate closure with authorized workflow, negative access tests where applicable, and recorded manual evidence |

### G
| ID | Requirement | Status | Dependency | Acceptance evidence required |
|---|---|---|---|---|
| SRM-095 | Central purchasing | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate central purchasing with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-096 | Direct showroom | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate direct showroom with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-097 | Quantity allocation | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate quantity allocation with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-098 | Delivery instructions | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate delivery instructions with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-099 | Revision history | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate revision history with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-100 | Reservation | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate reservation with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-101 | Budget allocation | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate budget allocation with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-102 | Sales recommendations | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate sales recommendations with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-103 | Stock recommendations | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate stock recommendations with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-104 | Redistribution | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate redistribution with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-105 | Confirmation locking | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate confirmation locking with authorized workflow, negative access tests where applicable, and recorded manual evidence |

### H
| ID | Requirement | Status | Dependency | Acceptance evidence required |
|---|---|---|---|---|
| SRM-106 | Shipment notification | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate shipment notification with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-107 | Dispatch ETA | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate dispatch eta with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-108 | Transport tracking | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate transport tracking with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-109 | E-way bill | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate e-way bill with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-110 | Partial delivery | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate partial delivery with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-111 | GRN | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate grn with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-112 | Quantity verification | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate quantity verification with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-113 | Quality inspection | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate quality inspection with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-114 | Damage | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate damage with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-115 | Shortage excess | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate shortage excess with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-116 | Returns | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate returns with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-117 | Replacement | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate replacement with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-118 | Debit note | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate debit note with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-119 | Delay escalation | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate delay escalation with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-120 | On-time performance | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate on-time performance with authorized workflow, negative access tests where applicable, and recorded manual evidence |

### I
| ID | Requirement | Status | Dependency | Acceptance evidence required |
|---|---|---|---|---|
| SRM-121 | Invoice submission | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate invoice submission with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-122 | GST validation | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate gst validation with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-123 | GST HSN masters | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate gst hsn masters with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-124 | CGST SGST IGST cess | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate cgst sgst igst cess with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-125 | IRN QR | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate irn qr with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-126 | Three way matching | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate three way matching with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-127 | Duplicate invoices | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate duplicate invoices with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-128 | Credit debit notes | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate credit debit notes with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-129 | Due dates | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate due dates with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-130 | MSME compliance | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate msme compliance with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-131 | TDS TCS | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate tds tcs with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-132 | Advances | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate advances with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-133 | Outstanding | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate outstanding with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-134 | Payment integration | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate payment integration with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-135 | Accounting reconciliation | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate accounting reconciliation with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-136 | Retention | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate retention with authorized workflow, negative access tests where applicable, and recorded manual evidence |

### J
| ID | Requirement | Status | Dependency | Acceptance evidence required |
|---|---|---|---|---|
| SRM-137 | Versioned REST | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate versioned rest with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-138 | OpenAPI | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate openapi with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-139 | API credentials | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate api credentials with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-140 | Scopes | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate scopes with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-141 | Vendor API | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate vendor api with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-142 | Product masters API | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate product masters api with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-143 | Submission API | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate submission api with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-144 | Decision API | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate decision api with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-145 | Allocation API | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate allocation api with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-146 | PO API | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate po api with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-147 | Shipment GRN API | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate shipment grn api with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-148 | Invoice payment API | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate invoice payment api with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-149 | Reporting API | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate reporting api with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-150 | Webhooks | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate webhooks with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-151 | Bulk API | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate bulk api with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-152 | Incremental sync | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate incremental sync with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-153 | Idempotency | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate idempotency with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-154 | Rate limiting | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate rate limiting with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-155 | Usage monitoring | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate usage monitoring with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-156 | ERP reconciliation | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate erp reconciliation with authorized workflow, negative access tests where applicable, and recorded manual evidence |

### K
| ID | Requirement | Status | Dependency | Acceptance evidence required |
|---|---|---|---|---|
| SRM-157 | Executive dashboard | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate executive dashboard with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-158 | Purchase dashboard | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate purchase dashboard with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-159 | Vendor dashboard | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate vendor dashboard with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-160 | Showroom dashboard | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate showroom dashboard with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-161 | Finance dashboard | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate finance dashboard with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-162 | Admin dashboard | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate admin dashboard with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-163 | Vendor performance | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate vendor performance with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-164 | Category fabric | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate category fabric with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-165 | Colour design | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate colour design with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-166 | Showroom purchasing | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate showroom purchasing with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-167 | Spend | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate spend with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-168 | Approval ageing | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate approval ageing with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-169 | Open POs | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate open pos with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-170 | Delivery performance | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate delivery performance with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-171 | Quality returns | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate quality returns with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-172 | Outstanding ageing | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate outstanding ageing with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-173 | Compliance reports | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate compliance reports with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-174 | Filters | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate filters with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-175 | Excel CSV PDF | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate excel csv pdf with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-176 | Scheduled reports | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate scheduled reports with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-177 | Drilldown | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate drilldown with authorized workflow, negative access tests where applicable, and recorded manual evidence |

### L
| ID | Requirement | Status | Dependency | Acceptance evidence required |
|---|---|---|---|---|
| SRM-178 | Install | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate install with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-179 | Preserving update | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate preserving update with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-180 | Clean install | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate clean install with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-181 | Migration safety | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate migration safety with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-182 | Backup restore | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate backup restore with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-183 | Encrypted offsite | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate encrypted offsite with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-184 | Recovery drill | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate recovery drill with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-185 | Health monitoring | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate health monitoring with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-186 | DB performance | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate db performance with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-187 | Capacity | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate capacity with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-188 | Vulnerability management | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate vulnerability management with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-189 | Android iPhone | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate android iphone with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-190 | Accessibility | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate accessibility with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-191 | Load tests | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate load tests with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-192 | Documentation | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate documentation with authorized workflow, negative access tests where applicable, and recorded manual evidence |
| SRM-193 | Release rollback | PROPOSED | Approved specification; foundation and relevant security controls | Demonstrate release rollback with authorized workflow, negative access tests where applicable, and recorded manual evidence |

## PDS-001 / SRM-001 source reconciliation — 2026-12-25

Owner approved this documentation-only change. Reviewed exact main source `765cb461a6db9cd417177cd3bc8284f8b3c1780e` including routes, models, migrations, listed workflow code and test declarations. Existing 193 SRM IDs and earlier historical evidence are retained; presence in source is not proof of successful test execution or production behavior. No new feature implementation approval is implied.

| Requirement / existing IDs | Actual source at reviewed SHA | Disposition / remaining acceptance |
|---|---|---|
| FR-01 / VP-001 / SRM-021 | `config/user_management.py`, `account_views.py`, `VendorProfile`, `test_unified_vendor.py`, auth routes | Source present; run account lifecycle, role separation, existing disabled record and cross-vendor tests manually. |
| FR-02 / VP-002 / FR-05 | `config/catalog/products.py`, `Master`, `Product`, migrations 0002/0010 | One colour/photo product; private photo bytes in database; 12 MB/25 MP server checks and normalization; standard masters source present. Resolve PRD nonnegative versus model minimum 0.01 separately; validate mobile forms and duplicate submit/retry. |
| FR-03 / VP-003 | `config/catalog/review.py`, `Decision`, `Product.alternative_to`, migration 0004 and related routes | Review and alternatives present; verify state transitions, ownership, audit and race behavior. |
| FR-04 / VP-004 / VP-017 / SRM-097 | `config/catalog/allocation.py`, `Allocation`, migrations 0005/0007 | Confirmed uniqueness and positive/value constraints present; transactional quantity limits, concurrent requests and showroom scope still require runtime evidence. |
| VP-015/016 / SRM-014/015 | `LoginThrottle`, `AuditEvent`, migrations 0008/0009, `test_audit.py` | Model/source present; throttle abuse behavior, audit coverage/immutability/retention not established. |
| Notifications and reports / VP-018 / SRM-157–177 | `config/catalog/notifications.py`, `reports.py`, inbox/read, reports and activity routes | Source has notification inbox and purchasing summaries/CSV with formula-escape helper. Current cohort uses creation date, average decision age from creation and some showroom amounts from current product price. Reconcile to approved submitted events, snapshots and role scopes; no false zero/savings or API parity claim. |
| FR-06 / VP-010 / SRM purchasing, delivery, finance | No PO/receipt/invoice models or versioned API routes identified in reviewed source | Proposed only; separate approval required. |
| VP-012 | Owner-approved roadmap Visual Buying Board | PLANNED, not coded; no duplicate SRM proposal. |
| VP-005/006/019, SRM-178–193 | `install.sh`, `update.sh`, `clean-install.sh`, Compose overlay, database recovery and deployment tests | Historical successful CI and owner live report are not current deployment qualification. Apply JSPL-INFRA-STD-001 v1.1; manual isolated install/update/restore, HTTPS/access and physical mobile acceptance gates. |
| VP-008 / SRM-001 | No `.github/workflows/ci.yml` in exact tree; local tests exist | Owner-approved no-CI policy. Use manual/local tests and exact SHA evidence; no CI reintroduction. |
| API (SRM-137–156) | `config/urls.py` exposes browser actions and JSON health only; no `/api/v1/` business endpoints | API standard and module coverage matrix in [docs/API-STANDARD.md](docs/API-STANDARD.md); each implementation remains proposed and requires approval. |
| Legal applicability (SRM-003) | [docs/COMPLIANCE.md](docs/COMPLIANCE.md) covers candidate obligations | Applicability/effective dates, responsible legal/finance review and acceptance evidence open. No certification claim. |

SRM-001 document reconciliation completed at source-inspection scope; acceptance is documentation review and byte-verification of committed source, not a runtime test. Future implementation uses one approved item, manual test evidence, direct main, then next approval. Owner: unassigned for execution unless specified; reviewer: BNSH.ai, 2026-12-25. Remaining risks: access isolation, report accuracy, change safety, API and legal qualification.


### SRM-009 implementation evidence
Owner approved. Django groups and seven portal capabilities; migration 0011 preserves legacy Purchase permissions, Vendor boundary remains mandatory. Superadmin-only role management, grants/revocations audited. Tests config.test_rbac added at 48030e737aa83eebf5910d68fc4107333a3078dc. Manual execution and production migration pending. Existing account administration remains superadmin-only; entity/showroom scopes and future module roles pending. Login throttle typo record.expire_date corrected to record.expires. Residual risks: runtime migration, UI visibility and full regression not verified. No CI.

### SRM-010 owner approved
Scope model and migration 0012, superadmin configuration, global access fail-closed, legacy Purchase migration and new Purchase scope, regression tests through 5635f988a5179aca42384c8f95482f543f084d8e. Restricted users denied global routes; per-showroom/department record access not yet implemented because current product and allocation schema lacks department ownership and normalized allocation lines. Existing custom RBAC users without scope denied pending explicit assignment. Tests authored, not executed. No CI or deployment. Residual risk: incomplete scoped workflows and migration/runtime verification. SRM-009 tests also not executed.
