# CBR Construction — Leads scope traceability against three supplied RoofPro UI references

Reference 1: Leads List + Preview Drawer. Reference 2: Add New Lead. Reference 3: Lead Details.

## Status meanings

- **2A implemented**: endpoint and interactive frontend exist in these files; still requires Windows regression and browser acceptance tests.
- **Next Leads milestone**: targeted 2B/2C work, deliberately not represented as live now.
- **Dependency milestone**: will be connected only after the authoritative owning CRM module exists.

| Reference / Requirement | Planned implementation | Status |
|---|---|---|
| Leads list and 5 actual summary counts | Real company-scoped counts and paginated rows | 2A implemented |
| Search by name, email, phone, city, address | Validated server search + debounce | 2A implemented |
| Lead filters | Source, stage, service, assignee and date range | 2A implemented |
| Sorting, pagination, refresh | Whitelisted server sorting; page navigation | 2A implemented |
| Lead preview drawer | Real lead record, contact info, property, tags, assignment | 2A implemented |
| Open full lead from row/drawer | In-screen full detail navigation | 2A implemented |
| Add/edit customer contact | First/last, phone, email, preferences, residential/commercial | 2A implemented |
| Property section | Street, unit, city, state, postal code, country; Google Maps search | 2A implemented |
| True address verification/autocomplete/map preview | Requires geocoding provider + verified address status | Next Leads milestone |
| Service details | Roof service, type, urgency, min/max budget, description, storm/insurance flags | 2A implemented |
| Lead source, status, priority, assignment | Validated fields, org member choice and role checks | 2A implemented |
| Follow-up | Creates real task with due date/time; not a fake appointment | 2A implemented |
| Internal notes | Stored per lead with author + timeline event | 2A implemented |
| Tags | Validated array, 20 tags max, no duplicates | 2A implemented |
| Attachments/photos with upload, secure retrieval, preview and deletion | Private server-side storage, authorization, 10MB checks | Next Leads milestone |
| Activity timeline | Created/updated/status/assignment/note/task/archive/restore audit events | 2A implemented |
| Live phone/email/SMS logs and task integration | Connect communications history and external providers | Dependency: Communications/Automations |
| Task creation and completion | Separate tenant-protected task model/endpoints | 2A implemented |
| Lead archive/restore | Manager-only soft archive, records preserved | 2A implemented |
| Duplicate warning | Company-scoped email and normalized-phone match | 2A implemented |
| Duplicate merging and conflict resolution | Merge audit, customer/property ownership reconciliation | Next Leads milestone |
| CSV export | Manager-only, company-scoped, formula-safe CSV | 2A implemented |
| CSV import | Preview, column mapping, dry-run, validation/errors, duplicate policy, idempotency | Next Leads milestone |
| Bulk actions/select all | Permission-checked batch archive/assignment/status with transaction rules | Next Leads milestone |
| Lead statistics month-over-month % | Require calculated comparison with a defined prior period | Next Leads milestone |
| Lost stage reason/history | Lead stage updates available; advanced stages and reasons owned by Pipeline | Dependency: Module 3 |
| Won stage and deal amount | Protected; not permitted to fabricate a deal | Dependency: Module 3 |
| Convert lead into customer; connect existing customer | Reuse contact/property, preserve original lead and history | Dependency: Module 4 |
| Appointment scheduling/inspection and upcoming appointment card | Real appointment model and calendar availability | Dependency: Module 6 |
| Estimates, contracts, projects | One-to-many linked records and conversion actions | Dependencies: Modules 8–10 |
| Lead dashboard Total Leads / Recent Leads / By Source | Dashboard provider + read-only lead aggregates, test tenant isolation | Next Leads milestone |
| Email templates, SMS, call tracking, automation | Provider integrations, opt-in/consent, activities and audit | Dependencies: Communications/Automations |
| Responsive fixed layout | Existing app shell retained; Leads panel scroll at desktop, natural mobile scroll | 2A CSS built; browser QA pending |
| Accessibility | Labels, focus indicators, semantic buttons, busy/errors; full keyboard and screenreader QA | Partially built; QA pending |
| Role authorization | Owner/admin/sales_manager all; sales_rep only assigned or personally created; others denied | 2A implemented |
| Multi-company access | `X-Organization-ID` resolved by backend, no tenant ID from form | 2A implemented |
| Audit and CSRF | Django CSRF-protected write APIs; immutable LeadActivity for changes | 2A implemented |

**Critical rule:** Buttons for unavailable integrations remain disabled or explicitly labeled until their supporting domain modules are implemented. Do not show fabricated opportunity values, sample contacts, project photos, calendars, or lead-growth percentages.
