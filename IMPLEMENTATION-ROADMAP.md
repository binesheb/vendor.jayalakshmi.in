# Implementation and verification tracker

All entries OPEN unless objective evidence is recorded. No release authorized.

| ID | Severity | Evidence / gap | Remediation | Dependencies | Acceptance criteria | Status | Verification / reviewer / date | Residual risk |
|---|---|---|---|---|---|---|---|---|
| VP-001 | High | Empty application | Implement schema, migrations and authentication | PRD | FR-01 tests pass | OPEN | None | Unauthorized access |
| VP-002 | High | No product submission | Implement vendor UI, validation and private uploads | VP-001 | FR-02 and upload security tests pass | OPEN | None | Data exposure |
| VP-003 | High | No approval workflow | Implement state transitions and audit trail | VP-002 | FR-03 tests pass | OPEN | None | Untraceable decisions |
| VP-004 | High | No allocations | Implement showroom master and transactional allocations | VP-003 | FR-04/05 concurrency and permissions tests pass | OPEN | None | Over-allocation |
| VP-005 | High | No deployment | Docker Compose, install/update scripts, health checks | VP-001 | Clean Linux install on 3005 and update verified | OPEN | None | Downtime |
| VP-006 | High | No recovery | Backup/restore scripts and off-host policy | VP-005 | Restore drill passes | OPEN | None | Data loss |
| VP-007 | High | No security verification | Threat model, dependency scanning, RBAC/CSRF tests, secret checks | VP-001–006 | No unresolved high/critical release blockers | OPEN | None | Compromise |
| VP-008 | High | No CI | Add automated tests and container build | VP-001–005 | Green main workflow with recorded SHA | OPEN | None | Regression |
| VP-009 | Medium | Public repository | Confirm visibility with owner; never store sensitive data | Owner decision | Visibility reviewed and secret scan passes | OPEN | None | Source exposure |
| VP-010 | Medium | Procurement rules incomplete | Confirm PO and delivery requirements | Business decision | Approved specification and tests | OPEN | None | Workflow mismatch |

Owner: unassigned unless explicitly designated. Use stable IDs, append dated evidence and reviewer identity; VERIFIED requires objective passing evidence. Keep PRD, code, migrations, tests and deployment documentation synchronized in each change.

## Foundation evidence — 2026-12-25
Operator reported successful Docker image build, network creation and healthy web container on port 3005. install.sh foundation smoke test passed on JSPL Linux server. Independent endpoint and CI checks remain pending. clean-install.sh and update.sh committed; operator reported resolving duplicate nested clone, but successful update health output not supplied. VP-005 remains OPEN for database-aware deployment.

## Approved administrator milestone
Initial account admin/admin, mandatory password change before dashboard access, Django password hashing, PostgreSQL persistence, logout and secure sessions. Bootstrap only on fresh database; updates must never reset passwords. Keep public access disabled until default credentials changed. Implement and test database-aware install, clean-install, update and recovery before release. VP-001 remains OPEN; authentication code not yet implemented.

## Mobile-first release gate — 2026-12-25
VP-011 | High | Mobile vendor implementation absent | Implement PRD FR-07–10, camera/gallery, drafts, retry, colour duplication and responsive navigation | Dependencies VP-001–003 | All PRD mobile acceptance tests and physical Android/iPhone checks pass | OPEN | Specification committed; implementation and verification pending; owner unassigned | Residual risk: failed submissions and mobile usability barriers.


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
