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
