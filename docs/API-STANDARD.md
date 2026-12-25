# Compliance register — applicability review required
India, including Kerala and Karnataka operations. This is a design register, not legal certification. Finance/legal owners to confirm applicability, effective dates, exemptions and evidence before release.
| Area | Applicability / controls | Evidence |
|---|---|---|
| DPDP Act 2023 and Rules 2025 | phased commencement; personal contact and account data; notices, lawful purpose, minimization, rights, retention, processor controls, breach response | approved notice, rights and deletion tests |
| IT Act / CERT-In directions | applicable entity and incidents; synchronized clocks, 180-day applicable logs in India, six-hour reporting for specified incidents | incident drill and log retention evidence |
| GST | entity registrations, supply location, HSN, effective-dated rates, invoice particulars, credit/debit notes | finance-approved tax cases |
| E-invoice / e-way bill | turnover, transaction, goods movement and exemptions determine applicability; verify current notifications | IRN/QR and shipment cases |
| MSMED Act | qualifying micro/small suppliers; written terms max 45 days, otherwise appointed-day rules; track acceptance and disputes | finance-approved due-date cases |
| Income tax | applicable withholding and payment rules, effective dates and thresholds | accountant-approved reconciliation |
| Companies Act | applicable books and audit retention, accounting software audit trail where applicable | retention and audit evidence |
| Contract / IP | vendor agreements, photo rights, trademark complaints | approved agreements and complaint process |
| Legal Metrology / textile rules | applicable product packaging, labelling and declarations | category-specific checklist |
Official verification sources: https://www.meity.gov.in/ ; https://www.cert-in.org.in/ ; https://cbic-gst.gov.in/ ; https://www.indiacode.nic.in/ ; https://www.incometax.gov.in/ ; https://www.mca.gov.in/ . All applicability statuses OPEN pending current legal review. Do not hardcode tax thresholds or claim compliance before signoff.

## Current route coverage matrix (source 765cb461a6db9cd417177cd3bc8284f8b3c1780e, 2026-12-25)
No versioned REST business API was present in reviewed `config/urls.py`. `/health/` returns a service health response, not business data. Browser routes are not public integration APIs. The following map points to existing SRM IDs; no new scope or implementation approved. Preserve same domain validation in UI and API.

| SRM scope | Existing UI/source | Planned authorized pull | Planned authorized push | Gate |
|---|---|---|---|---|
| SRM-141 Vendor API | `admin/accounts/`, profile/actions | scoped vendor profile/contact/status | create/update/disable only authorized admin; no password disclosure or raw delete | Proposed |
| SRM-142 Product masters API | `admin/catalog/` masters/showrooms | filtered active masters | validated idempotent master create/update for authorized admin | Proposed |
| SRM-143 Submission API | `products/`, new/edit/photo/alternative | own submissions/status/photo, purchasing permitted read | draft/submit/alternative; separate photo upload; idempotency and validation | Proposed |
| SRM-144 Decision API | `purchase/review/` review detail | authorized decisions/history | explicit state transition with version check and actor audit; no arbitrary status writes | Proposed |
| SRM-145 Allocation API | `purchase/review/<uuid>/allocation/` | permitted allocations and quantities | transactional approved-only allocation, version and quantity validation | Proposed |
| SRM-146–148 Procurement/finance | PO, shipment, GRN, invoice/payment entities not present | role-scoped as later approved | domain-specific operations after separate business approval | Proposed |
| SRM-149 Reporting API | `reports/`, `admin/activity/`, notification inbox | scoped reconciled report/dashboards, read-only audit, own notifications | no report/audit mutation; only authorized notification acknowledgement where approved | Proposed |
| SRM-137–140, 150–156 foundation | no separate contract/credentials/webhooks identified | OpenAPI, examples and scoped integration reads | credential lifecycle, idempotency, bulk validation, signed callbacks as individually approved | Proposed |

API implementation acceptance: authentication and object/role/field authorization, shared domain rules, negative cross-vendor/showroom cases, versioned contract/examples, bounded pagination/filter, idempotency/concurrency and audit, valid/invalid requests, UI/source reconciliation and manual exact-commit evidence. Passwords, tokens, private document bytes and audit modification remain excluded from unrestricted read/write. No production API deployment in this change.
