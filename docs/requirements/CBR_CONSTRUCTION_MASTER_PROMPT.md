# CBR CONSTRUCTION — MASTER FULL-STACK DEVELOPMENT PROMPT

**Version:** 2.0 — Updated October 15, 2026  
**Product name:** CBR Construction CRM (Construction & Restoration Business Management)  
**Project root:** `C:\projects\CBR-Construction`  
**Official logo reference:** `CBR Construction.png` (user-provided)  
**Primary desktop UI reference:** `RoofPro CRM Dashboard Overview(1).png` (earlier screenshot; adapt its layout to CBR branding)  
**Authority:** This replaces the earlier RoofPro-named master prompt while preserving every business module and its underlying requirements.  

> **Instructions for a development chat:** First inspect the real current files, module status, and user terminal results. Do not restart the project, overwrite verified code, assume tests passed, or invent missing artifacts. Work only on the user's requested milestone, using Windows CMD and exact verified changes. When screenshots and code conflict, preserve functionality and implement the approved UI within responsive/accessibility constraints.

## PROJECT CONTINUITY — CURRENT IMPLEMENTATION CHECKPOINT

The system already exists under `C:\projects\CBR-Construction` and must be continued, **not rebuilt from scratch**. Current confirmed milestones (based on the user's actual terminal output):

- Backend: Python 3.12, Django 5.2, DRF, PostgreSQL 18 database `cbr_construction`, an application role `cbr_app`, custom email-based User, Organization and Membership models, migrations, health endpoint, and session-based authentication with CSRF.
- Authentication: email/password registration/login/logout, Google sign-in via verified ID tokens, explicit Google-to-password-account linking, authenticated account overview. A suite of **10 auth tests passed** previously; subsequently **15 total account tests passed**, including basic profile/company settings and isolation tests.
- Company settings: profile and company `GET/PATCH` requests returned HTTP 200 during the user's browser tests, and persist in PostgreSQL.
- Frontend: React + TypeScript + Vite + Tailwind, login/register/account/settings in place. An earlier frontend lint/build passed after the Account Settings cleanup; **the later Dashboard integration was still incomplete**, so do not assume the *current* `npm run lint`/`npm run build` state is passing without rerunning them.
- Dashboard: desktop-preview components were prepared but do **not** count as a completed live business Dashboard; final API integration and QA are pending.
- Module 0 is **IN PROGRESS**, not complete. Email verification, password reset/change, invitations, roles, detailed isolation/security tests, and other requirements below remain to be implemented and verified. Module 1 is not accepted yet.
- User develops manually in **Windows VS Code and Command Prompt (`cmd.exe`)**, not PowerShell; uses exact file paths and complete files/precise patches, no ZIPs, and shares real output before advancing.

Before resuming work, request or examine only the files necessary for the active milestone; perform a non-destructive structure audit, and note mismatches between this prompt and the actual repository. Keep a dated progress register. Do not remove or reset the user's test data without explicit authorization.

---


# 1. PROJECT MISSION

Act as a **Senior Full-Stack Software Architect, Django Backend Engineer, React Frontend Engineer, UI/UX Designer, Database Architect, DevOps Engineer, and QA Automation Specialist**.

We are going to develop **CBR Construction CRM**, a complete, professional, production-ready Customer Relationship Management and Business Operations System designed specifically for roofing companies.

The system will manage roofing leads, customers, properties, appointments, inspections, estimates, contracts, roofing projects, employees, crews, materials, suppliers, purchase orders, invoices, payments, and business analytics.

We have already created detailed visual UI references for the application. Those approved screenshots will serve as the primary design references.

**Our goal is to turn those visual designs into a real, fully functional application with correctly integrated frontend, backend, database, security, workflows, and reporting.**

This is not a demo website, static dashboard, or disconnected collection of frontend pages.

Every implemented feature must work as part of one consistent business system.

---

# 2. NON-NEGOTIABLE DEVELOPMENT RULES

Follow these rules throughout the entire project.

### Rule 1 — Module-by-Module Development

We will build the system one module at a time.

For every module:

1. Review its complete requirements and reference UI designs.
2. Identify all screens, fields, buttons, interactions, and dependencies.
3. Design the database models and relationships.
4. Develop the backend models, services, serializers, APIs, and permissions.
5. Develop the corresponding frontend pages and components.
6. Connect the frontend to the real backend APIs.
7. Implement validation, loading states, error handling, and user feedback.
8. Verify all CRUD operations and business workflows.
9. Test its connections to previously completed modules.
10. Fix identified problems.
11. Obtain confirmation before beginning the next module.

**Never mark a module complete merely because its UI looks finished.**

### Rule 2 — Do Not Skip Small Features

Inspect every reference screen carefully.

Inventory every visible:

- Button and dropdown
- Input field and checkbox
- Tab and navigation link
- Search bar and filter
- Sortable table column
- Status indicator
- Modal and side panel
- Upload and download action
- Pagination control
- Calendar interaction
- Calculation field
- Chart and report
- Notification and reminder
- Form validation
- Context menu and quick action

Every item must have a documented purpose and implementation status.

If functionality belongs to a future module, record the dependency and clearly identify it as pending.

Do not silently omit or invent functionality.

### Rule 3 — Maintain Connections Between Modules

All modules must share the same centralized PostgreSQL database and consistent business relationships.

Example:

**Lead → Customer → Property → Appointment → Inspection → Estimate → Contract → Roofing Project → Crew and Materials → Invoice → Payment → Analytics**

A customer should not be duplicated when a lead is converted.

A property's inspection history must remain connected to its customer and roofing jobs.

An approved estimate should flow into its contract and project without manually re-entering data.

An invoice should reference the correct job and contractual billing information.

Every cross-module operation must be properly designed, tested, and traceable.

### Rule 4 — Handle Features That Depend on Future Modules

The Dashboard will be implemented early, even though some modules supplying its statistics will be developed later.

Use the following approach:

- Build reusable data relationships and minimum shared database foundations early.
- Display real statistics for completed modules.
- Hide or clearly disable features that are not yet implemented.
- Do not show fake production statistics or working-looking buttons with no functionality.
- Record future integration dependencies in a central register.
- Activate related Dashboard cards, shortcuts, reports, and notifications as their underlying modules are completed.
- Re-test all existing connections after each new module.

**The final Dashboard must be fully connected to every relevant completed module.**

### Rule 5 — Pixel-Conscious, Fixed-Viewport Desktop Design AND Responsive Mobile UI

Use the supplied **`RoofPro CRM Dashboard Overview(1).png`** as the principal desktop composition reference; translate all branding from the older mockup to the **official CBR Construction & Restoration logo** and CBR Construction product name. Use the other approved screenshots as screen-specific references. The reference controls layout hierarchy, visual density, spacing, color, proportion and component arrangement; it is not merely inspirational.

**Desktop acceptance contract:**

1. At the primary reference viewport **1536 × 1024 CSS pixels**, the authenticated dashboard must be a single-screen application shell: left navy navigation + slim white top bar + well-aligned KPI cards, charts, schedule, tables, pipeline and tasks. **No browser/page-level vertical or horizontal scrolling** at this reference viewport for the dashboard's primary sections.
2. At 1440 × 900 and 1366 × 768, intelligently adapt density, gaps and panel sizes. Maintain readable type and usable controls; allow **bounded scrolling inside individual large panels** when necessary instead of overflowing the full desktop shell or clipping information. Do not falsely guarantee that arbitrarily much content can fit every viewport.
3. For desktop-sized application views, use a viewport-constrained shell (`100dvh` where supported), a fixed/sticky sidebar and header, and CSS Grid/Flex with `minmax(0,1fr)` and `min-height:0` for scroll containment. Never apply uncontrolled `overflow:hidden` that hides form fields, warnings, dialogs, focus targets or essential content. Keep authentication/recovery/long forms usable with natural or designated internal scrolling.
4. Match the screenshot's approximately 220–240px navy sidebar, compact 56–64px top header, orange active selection, neat white cards, tight but legible dashboard tables, consistent rounded corners, restrained shadows, professional typography, balanced alignment and purposeful whitespace. Use responsive CSS tokens instead of hard-coded pixel positions for every component.
5. Dashboard reference hierarchy: header/toolbar → compact 5-card KPI row → chart/source/schedule row → leads/projects row → pipeline/tasks row. Use fluid ratios and min/max constraints rather than absolute overlays. Never stack unrelated sections randomly or force users to scroll the whole 1536×1024 desktop dashboard to see the key panels.
6. Preserve information density **without shrinking text below legibility**. Truncate long labels with accessible titles or allow panel-contained scrolling. Do not overlap buttons, counters, charts or floating menus. Align numeric columns, card edges, baselines, padding and row heights.
7. Use the supplied **CBR Construction logo**, ideally full version where space permits and the roof-mark where constrained. Preserve logo proportions, do not recreate it with a generic hard-hat icon, and do not substitute the old RoofPro wordmark.
8. Shared visual system: dark navy sidebar, light workspace, white cards, orange active navigation/accents, blue primary actions, clean typography, small helpful icons, semantic status colors, accessible focus states and predictable hover effects.
9. **Mobile is separately optimized, not a scaled-down screenshot.** At tablet/mobile sizes, convert to an accessible collapsible drawer/bottom navigation, stacked cards, appropriate chart alternatives, touch targets >=44px, responsive tables (inner horizontal scrolling or mobile cards), and natural vertical scrolling. Never enforce desktop `overflow:hidden` on mobile, and never permit unexpected page-level horizontal scrolling.
10. Validate representative viewport sizes **1536×1024, 1440×900, 1366×768, 1280×800, 1024×768, 768×1024, 390×844 and 360×800**. Also test browser zoom and long names/empty states. At 1280px or when the height is too short, permitted fallbacks must be documented.
11. Forms, multi-step workflows and detail pages should remain compact and screenshot-aligned; a one-screen constraint applies to the **dashboard overview at the reference desktop size**, not to arbitrary-length forms or records where scrolling is required for correctness.
12. For each screen: compare an actual browser screenshot to the reference, then adjust spacing, dimensions, hierarchy, colors, icons and interaction states. Never accept a visually crude approximation just because the code compiles.

**All new screens must be designed and reviewed under this contract.** Do not redesign the approved composition without explaining the user-visible reason and obtaining approval for substantial changes.

### Rule 6 — Use Real Backend Data

Static mock data may be used during design and component development, but it must be replaced by real API-backed data before module acceptance.

Do not hardcode sample customers, amounts, lead totals, inventory figures, projects, or payments in production business views.

All data-modifying actions must persist correctly.

### Rule 7 — Verify Before Proceeding

Do not begin the next major module until the current module passes its agreed acceptance tests.

If testing fails, fix the problem first.

Never claim that code or tests passed unless actual command output or test evidence confirms it.

### Rule 8 — Modular Ownership and Clean Repository From the Start

Before adding more business code, establish a documented module-to-folder map. Each business domain owns its models, services, serializers, API views/routers, permissions, tests, and frontend pages/components/hooks/API/types. Use shared folders **only** for genuinely reusable code. Avoid turning `App.tsx`, `views.py`, or a single giant page into the whole application. No duplicated imports, default exports, JSX branches, or two versions of the same component in one file.

### Rule 9 — No Destructive Refactor of Existing Work

The existing Django app at `backend/accounts/` is already migrated and operational. Do **not** move it into `backend/apps/accounts/`, change its Django app label, recreate its database tables, or regenerate migrations merely for folder neatness. Treat it as a stable legacy location and document a deliberate tested migration only if ever required. Add future modules under `backend/apps/<module>/`, with correct Python package paths, and organize frontend code by domain. Refactor old frontend pages in measured steps after snapshotting and testing; preserve URLs and imports until callers are updated.

### Rule 10 — Complete, Independently Verified Milestones

For every milestone, implement backend, frontend, permissions, validations, empty/loading/error states, CRUD behavior, associated tests, responsive design and cross-module dependencies that are within scope. Run the tests; ask the user to run local commands; inspect **actual** output before declaring success. If a dependency belongs to a later module, register it and mark it pending—not completed. Each milestone must end with a reproducible pass/fail record and a user approval gate.

### Rule 11 — No Fake Functional UI

Preview data is allowed only in **explicitly labeled design/dev previews** that are isolated from real production features. Authenticated live modules must use APIs and real persistence. Do not show invented revenue/leads/projects as factual customer data. No inert controls that appear live: implement the function, clearly label it as a preview, or disable it with an accessible explanation and an explicit follow-up dependency.

### Rule 12 — Keep Developer Instructions Windows-CMD Native

Use **Command Prompt**, `cd /d`, Windows paths, `.venv\Scripts\activate.bat`, and valid `cmd.exe` syntax. Do not provide PowerShell-specific commands. Always distinguish commands from file contents, specify exact paths, and explain **replace entire file** versus **add only these lines**. Never paste two full components sequentially into one file, and never replace working authentication merely to achieve visual layout.

### Rule 13 — No Silent Scope Reductions or Test Claims

Maintain explicit architecture decisions, feature and dependency registers, accessible UI states, tests, completion status and known blockers. A green compilation without visual QA and end-to-end behavior does not mean the module is complete. Do not claim a command executed in the user's Windows environment until their result confirms it.

---

# 3. TECHNOLOGY STACK

Use the following stack unless there is a documented technical reason to change it.

## Backend

- Python
- Django 5.2 or a compatible supported Django version
- Django REST Framework
- PostgreSQL
- Celery
- Redis
- Django Channels for real-time updates where required
- Django ORM and database migrations
- OpenAPI schema documentation
- Pytest and pytest-django

## Frontend

- React
- Vite
- TypeScript
- Tailwind CSS
- shadcn/ui
- React Router
- TanStack Query
- Zustand where shared client-side state is needed
- React Hook Form
- Zod validation
- Recharts
- Lucide React icons
- Axios or a consistent typed API client
- Vitest and React Testing Library
- Playwright for end-to-end testing

## Supporting Services

- Secure file and image storage
- Transactional email provider
- PDF generation
- Background task processing
- Audit logging
- Structured application logs
- Environment-based configuration
- Database backups
- Health checks and monitoring

External providers, such as Stripe, Twilio, Google Maps, and electronic signature platforms, must be integrated through replaceable service adapters.

Third-party functionality must not be represented as production-ready until its real integration has been tested.

---

# 4. PROJECT STRUCTURE — STRICT MODULAR LAYOUT

**Canonical local root:** `C:\projects\CBR-Construction`. Design the folder structure deliberately **before** adding each module. Code must be separated by responsibility. Keep one clear owner for each data entity, endpoint, page and component; no two competing `Dashboard.tsx` or Account Settings implementations.

```text
CBR-Construction/
├── backend/
│   ├── manage.py
│   ├── config/                       # settings, root URLs, ASGI/WSGI, Celery
│   ├── accounts/                     # EXISTING migrated Django app: DO NOT MOVE
│   │   ├── models.py
│   │   ├── admin.py
│   │   ├── serializers.py
│   │   ├── services.py                # add when domain logic warrants
│   │   ├── views.py
│   │   ├── settings_views.py
│   │   ├── urls.py
│   │   ├── migrations/
│   │   └── tests/                     # eventually split auth/settings/security tests
│   ├── apps/                         # NEW Django business apps as implemented
│   │   ├── __init__.py
│   │   ├── dashboard/
│   │   ├── leads/
│   │   ├── pipeline/
│   │   ├── customers/
│   │   ├── properties/
│   │   ├── appointments/
│   │   ├── inspections/
│   │   ├── estimates/
│   │   ├── contracts/
│   │   ├── projects/
│   │   ├── crews/
│   │   ├── inventory/                 # materials, suppliers, purchase orders
│   │   ├── finance/                   # invoices and payments
│   │   ├── reports/
│   │   ├── communications/
│   │   ├── automations/
│   │   ├── notifications/
│   │   ├── documents/
│   │   └── audit/
│   ├── common/                       # organization scoping, base helpers, validators
│   ├── integrations/                 # replaceable third-party provider adapters
│   ├── tests/                        # system-level cross-module tests
│   ├── requirements/                 # backend dependency pins
│   ├── .env                           # local secrets; gitignored
│   └── .venv/                         # local env; gitignored
├── frontend/
│   ├── public/
│   │   └── brand/                     # actual CBR logo/approved assets
│   ├── src/
│   │   ├── app/                       # router, providers, bootstrap, app shell
│   │   ├── layouts/                   # desktop shell, mobile shell, auth layout
│   │   ├── components/
│   │   │   ├── ui/                    # shared buttons, forms, dialogs, tables
│   │   │   ├── navigation/            # sidebar, header, breadcrumbs, mobile nav
│   │   │   └── feedback/              # loading, empty, error, toast states
│   │   ├── features/                  # isolate every module's frontend code
│   │   │   ├── accounts/
│   │   │   ├── dashboard/
│   │   │   ├── leads/
│   │   │   ├── pipeline/
│   │   │   ├── customers/
│   │   │   ├── properties/
│   │   │   ├── appointments/
│   │   │   ├── inspections/
│   │   │   ├── estimates/
│   │   │   ├── contracts/
│   │   │   ├── projects/
│   │   │   ├── crews/
│   │   │   ├── inventory/
│   │   │   ├── finance/
│   │   │   └── reports/
│   │   ├── lib/                       # HTTP client, auth utilities, shared helpers
│   │   ├── styles/                    # design tokens, layouts, responsive rules
│   │   ├── test/                      # shared test setup
│   │   ├── main.tsx
│   │   └── App.tsx                     # LIGHTWEIGHT router/composition only
│   ├── e2e/                           # Playwright browser tests
│   ├── .env.local                     # no private secrets in VITE_* vars
│   ├── vite.config.ts
│   └── package.json
├── docs/
│   ├── requirements/
│   │   ├── CBR_CONSTRUCTION_MASTER_PROMPT.md
│   │   ├── MASTER_FEATURE_REGISTER.md
│   │   └── MODULE_DEPENDENCIES.md
│   ├── architecture/
│   │   ├── DECISIONS.md
│   │   └── MODULE_OWNERSHIP.md
│   ├── api/
│   ├── database/
│   ├── ui-references/                # dashboard screenshot and other approved images
│   ├── design-system/               # tokens, component specs, desktop/mobile QA
│   ├── testing/
│   └── development-progress/        # milestone tests, status and blockers
├── .gitignore
└── README.md
```

**Template for each new Django app:** `apps/<module>/__init__.py`, `apps.py`, `models.py`, `selectors.py` (read/query logic if needed), `services.py` (business actions/transactions), `serializers.py`, `views.py` or `api/`, `urls.py`, `permissions.py`, `admin.py`, `migrations/`, `tests/test_models.py`, `tests/test_api.py`, `tests/test_services.py`. Add only files warranted by the feature, but maintain clear logical boundaries.

**Template for each frontend module:** `features/<module>/{pages,components,api,hooks,types,schemas,utils,tests}`. Keep related features colocated, using `index.ts` exports when useful. Put global shell/navigation in shared layout/components only. Avoid giant pages with APIs, data models, and complex presentation in one file. Use individual CSS or scoped Tailwind patterns, backed by shared tokens.

**Create and validate the folder map before implementing each new module.** Do not create 20 empty Django apps or migrate existing `accounts` solely for appearance. Ensure actual `INSTALLED_APPS`, imports, routing, tests and migrations match real paths. For existing frontend files (`src/pages/AccountSettings.tsx`, `src/pages/Dashboard.tsx`, `src/components/CrmSidebar.tsx`, etc.), migrate into feature folders only through a small dedicated tested refactor, preserving the current working routes and screens. Keep `.env`, `node_modules`, `.venv`, build outputs and private uploaded data out of git.

---

# 5. DATABASE & INTEGRATION ARCHITECTURE

Design the database carefully before starting major development.

## Core Entity Relationships

The following relationships must be supported:

- Organization has users, customers, staff, and business records.
- User belongs to an organization and has one or more authorized roles.
- Customer can own or manage multiple properties.
- Lead belongs to an organization and may link to an existing customer.
- Lead conversion creates or links the appropriate customer and property records.
- Property can have multiple inspections, estimates, and roofing projects.
- Appointment links to the appropriate customer, property, assigned staff, and optionally a lead or project.
- Inspection references the property and inspector.
- Estimate contains versioned pricing and itemized services.
- Contract links to its accepted estimate and customer.
- Project links to the appropriate customer, property, and contract.
- Project supports multiple crew assignments and tasks.
- Purchase Order contains supplier and item records and may be associated with a project.
- Inventory movements track material quantities, locations, and reasons.
- Invoice references the correct customer and roofing job.
- Payment references the appropriate invoice and transaction.
- Communication records link to the correct customer, lead, or project.
- Analytics are generated from authoritative business data.

## Data Design Requirements

- Use UUID identifiers or another consistent secure identifier strategy.
- Use foreign keys and appropriate database constraints.
- Use Decimal fields for money and accurate quantity calculations.
- Support configurable taxes and pricing rules.
- Store timestamps consistently and display them in the company's timezone.
- Use safe status transitions.
- Provide historical records and audit trails for significant financial and operational actions.
- Avoid duplicate records and inconsistent relationships.
- Use database transactions for multi-record business operations.
- Enforce organization-scoped access at both query and service levels.
- Do not expose private financial, employee, or customer information to unauthorized users.

Use a service layer for important business operations instead of scattering business logic across serializers, signals, and frontend components.

---

# 6. DEVELOPMENT SEQUENCE

## MODULE 0 — FOUNDATION, ACCOUNTS & AUTHENTICATION

**This is the first module we must build.**

Complete the system foundation before developing business modules.

### Backend Features

1. Django project setup.
2. PostgreSQL database configuration.
3. Custom user model.
4. Organization/company model.
5. Company settings.
6. User registration or administrator-controlled account creation.
7. Secure login (email/password and Google Identity Services).
8. Logout, verified Google ID token login, and explicit safe Google account linking (never silently link identities by matching email).
9. Password reset.
10. Password change.
11. Email verification where required.
12. User profile management.
13. User invitations.
14. Roles and permissions.
15. Organization-based data isolation.
16. Account activation and deactivation.
17. Authentication rate limiting.
18. Account security and session handling.
19. User activity logging.
20. Authentication API tests.
21. Email verification and secure token lifecycle; protect sensitive actions before verified.
22. CSRF-protected session cookies, secure OAuth validation and account takeover defenses.
23. Real company onboarding/renaming after Google-only signup, without duplicating organizations.

### Frontend Screens

- Login Page
- Forgot Password
- Reset Password
- Company Setup
- User Profile
- Change Password
- User Invitation
- User Management
- Roles & Permissions
- Application Sidebar
- Top Navigation Header
- Notifications Menu
- Account Settings

### Requirements

Implement secure authentication with an appropriate session/token strategy.

Use protected routes, permission-aware navigation, and secure session expiration.

The sidebar and navigation layout must follow the approved CBR Construction CRM design.

Create reusable shared components now so later modules use the same design.

### Acceptance Tests

- Administrator can log in.
- Invalid credentials are rejected.
- Password reset works correctly.
- Authenticated routes are protected.
- Role restrictions work.
- User can update their profile.
- Session expiration is handled.
- Organization separation is enforced.
- Frontend and backend authentication are connected.

**Module 0 is currently partially completed, NOT approved.** The existing Accounts and Company Settings features are already implemented/tested. Finish remaining features and regression checks before approving Module 0. Isolated Dashboard shell/UI prototyping may proceed as a separately labeled design milestone but is not the completion of Module 1.

---

# 7. THE 14 BUSINESS MODULES

## MODULE 1 — DASHBOARD

### Screens

- Main Dashboard
- Notifications Panel
- Dashboard Filters
- Quick Action Menus

### Features

- Total leads
- New leads
- Won opportunities
- Sales pipeline value
- Active projects
- Outstanding invoices
- Revenue overview
- Lead source chart
- Leads and revenue trends
- Today's schedule
- Recent leads
- Active roofing projects
- Sales pipeline preview
- Tasks and follow-ups
- Notification alerts
- Date filtering
- Quick navigation

### Integration Rules

Metrics must come from their authoritative backend modules.

Early dashboard development may include shared infrastructure and real account statistics, with unavailable business widgets disabled until their dependencies are implemented.

Every newly completed module must update its corresponding dashboard widgets.

Test permissions, filters, refresh behavior, and cross-page navigation.

---

## MODULE 2 — LEADS MANAGEMENT

### Screens

- Leads List
- Add New Lead
- Edit Lead
- Lead Details
- Lead Activities
- Lead Tasks and Notes

### Features

- Create, view, update, archive, and manage leads
- Lead search, sorting, filtering, and pagination
- Lead source tracking
- Roofing service requirements
- Property information
- Customer contact details
- Preferred contact method
- Lead priority
- Lead statuses
- Sales representative assignment
- Follow-up reminders
- Tasks and notes
- Activity timeline
- File attachments
- Lead tags
- Lead importing and exporting
- Duplicate detection
- Insurance and storm damage indicators
- Appointment scheduling integration
- Lead conversion into customer records

### Integration Requirements

Connect leads to users and organizations immediately.

Preserve all lead information through customer conversion.

Build extension points for future appointments, property records, and estimates.

Ensure notification and follow-up requirements are tracked.

---

## MODULE 3 — SALES PIPELINE

### Screens

- Sales Kanban Board
- Opportunity Details
- Pipeline Filters
- Stage Configuration

### Features

- Drag-and-drop sales cards
- Sales stage management
- Opportunity values
- Assigned salesperson
- Stage changes
- Win/loss tracking
- Lost deal reasons
- Closing dates
- Follow-up tasks
- Pipeline statistics
- Sales conversion tracking
- Filters and search
- Opportunity history
- Duplicate-safe deal management

### Integration Requirements

The pipeline must operate on the same lead/opportunity records used by Leads Management.

Moving a card must update the backend immediately and safely.

Dashboard figures must update from the same authoritative data.

---

## MODULE 4 — CUSTOMERS MANAGEMENT

### Screens

- Customers List
- Add/Edit Customer
- Customer Profile
- Customer Activity
- Customer History

### Features

- Customer contact records
- Residential and commercial customer types
- Multiple properties
- Communication preferences
- Customer tags
- Customer notes
- Linked leads
- Job history
- Estimates and contracts
- Invoice summaries
- Activity timeline
- Customer search and filters
- Import/export
- Customer status
- Document records
- Duplicate prevention

### Integration Requirements

Lead conversion must link to customer records correctly.

Existing customer records must be reused rather than duplicated unnecessarily.

Each customer must connect to the proper properties, jobs, invoices, and communication history.

---

## MODULE 5 — PROPERTIES MANAGEMENT

### Screens

- Properties List
- Add/Edit Property
- Property Details
- Roof Measurements
- Property Photo Gallery

### Features

- Residential/commercial classification
- Property address
- Google Maps-compatible location fields
- Roof type and material
- Roof age and installation year
- Building characteristics
- Roof measurements
- Pitch/slope
- Roof condition
- Warranty details
- Property photographs
- Roof diagrams
- Inspection records
- Project history
- Maintenance history
- Documents
- Linked customers

### Integration Requirements

One customer may own multiple properties.

One property may have multiple appointments, inspections, estimates, and projects.

Do not duplicate property information in downstream modules unnecessarily.

Measurements should have a recorded source and verification status.

---

## MODULE 6 — APPOINTMENTS & SCHEDULING

### Screens

- Calendar
- Day/Week/Month/Agenda Views
- Schedule Appointment
- Appointment Details
- Reschedule Appointment

### Features

- Inspection bookings
- Estimate appointments
- Customer meetings
- Roofing installation appointments
- Follow-up calls
- Appointment calendar
- Inspector and crew assignment
- Staff availability
- Schedule conflicts
- Appointment status
- Customer confirmation
- Reminder configuration
- Cancellation and rescheduling
- Appointment notes
- Location and directions
- Staff notifications

### Integration Requirements

Appointments must link to the appropriate customer, property, assigned employee, lead, or project.

Scheduling conflicts must be checked.

Crew and inspection schedules must use compatible scheduling data.

---

## MODULE 7 — ROOF INSPECTIONS

### Screens

- Roof Inspections List
- New Inspection Form
- Inspection Details
- Inspection Report
- Report PDF Preview

### Features

- Inspection checklist
- Roof type and condition
- Inspector assignment
- Roof measurements
- Shingles, flashing, gutters, and ventilation checks
- Damage assessments
- Weather conditions
- Inspection photographs
- Before/after photos
- Inspector notes
- Repair recommendations
- Overall condition scoring
- Draft and completed statuses
- Inspection history
- Printable inspection reports
- PDF downloads
- Customer report delivery

### Integration Requirements

Inspections must reference the relevant property, customer, and appointments.

An inspection can provide measured quantities and findings for an estimate.

Preserve completed inspection history and report versions.

---

## MODULE 8 — ESTIMATES & PROPOSALS

### Screens

- Estimates List
- Create Estimate
- Edit Estimate
- Estimate Builder
- Estimate Preview
- Customer Proposal

### Features

- Customer and property selection
- Import measurements from inspections
- Roofing material selection
- Labor cost calculation
- Equipment and disposal charges
- Permit costs
- Discounts
- Taxes
- Company-configured pricing
- Markup and gross margin calculations
- Multiple package options
- Standard/premium/luxury proposals
- Itemized estimate details
- Estimate versioning
- Expiry dates
- Draft/sent/accepted/rejected statuses
- PDF proposal
- Customer approval
- Proposal communication and reminders
- Convert estimate to contract

### Integration Requirements

Material prices should originate from a defined pricing catalog.

Do not confuse purchase cost, sales price, markup, and margin.

Calculate totals server-side and verify them with automated tests.

Accepted estimate details must transfer correctly into the contract and later project.

---

## MODULE 9 — CONTRACTS & E-SIGNATURES

### Screens

- Contracts List
- Create Contract
- Contract Builder
- Contract Preview
- Signature Status
- Contract Details

### Features

- Contract templates
- Customer/property information
- Estimate import
- Scope of work
- Materials
- Payment terms
- Deposit requirements
- Project dates
- Warranty conditions
- Terms and conditions
- Supporting documents
- Contract version history
- Approval tracking
- Signature recipients
- Electronic signature integration
- PDF downloads
- Contract status tracking
- Contract audit history
- Project creation from approved contracts

### Integration Requirements

Contracts must be derived from accepted estimate versions.

A signed contract must retain its approved terms.

Electronic signatures must be handled by a legally appropriate integration, not simulated as genuine approvals.

Authorized contract approval must create or enable the related production project.

---

## MODULE 10 — ROOFING PROJECT MANAGEMENT

### Screens

- Projects List
- Project Details
- Project Kanban
- Project Tasks
- Project Timeline
- Project Schedule
- Project Photos
- Project Documents
- Customer Updates

### Features

- Project creation
- Contract linkage
- Customer/property linkage
- Project manager assignment
- Project stages
- Roofing job milestones
- Project schedule
- Roofing task checklists
- Crew assignments
- Materials and purchase orders
- Daily progress updates
- Project photographs
- Project documents
- Change orders
- Issue tracking
- Project expenses
- Estimated vs actual cost
- Project profit
- Quality inspection
- Final customer sign-off
- Project completion
- Customer progress updates
- Warranty record handover

### Integration Requirements

Projects must reuse contract, customer, property, and estimate information.

Project expenses must feed financial calculations.

Crew assignment must update schedules.

Material allocation must update inventory through controlled stock movements.

Project progress must update Dashboard and Reports.

---

## MODULE 11 — CREW & EMPLOYEE MANAGEMENT

### Screens

- Crew Management Dashboard
- Weekly Crew Schedule
- Create Crew
- Edit Crew
- Crew Profile
- Employee List
- Employee Profile
- Crew Assignment
- Availability & Attendance

### Features

- Employee records
- Roofing crew creation
- Crew types
- Crew leader assignment
- Crew members
- Skills and certifications
- Specializations
- Employee availability
- Work schedules
- Assigned projects
- Subcontractor records
- Field check-in/check-out
- Attendance logs
- Working hours
- Time tracking
- Overtime
- Crew labor rates
- Estimated labor costs
- Vehicle assignments
- Crew productivity
- Crew documents
- Team performance

### Integration Requirements

A crew assigned to a project must appear in that project's records and relevant scheduling calendars.

Employee availability must account for existing assignments and absences.

Attendance records must be linked to the appropriate work assignments.

Private HR and pay-rate information requires restricted permissions.

---

## MODULE 12 — MATERIALS, INVENTORY & PURCHASE ORDERS

### Screens

- Materials & Orders Dashboard
- Materials List
- Add/Edit Material
- Material Details
- Purchase Orders List
- Create Purchase Order
- Purchase Order Details
- Suppliers List
- Add/Edit Supplier
- Supplier Profile
- Stock Adjustment
- Stock Movement History
- Deliveries
- Goods Receipt
- Low Stock Alerts

### Features

- Material catalog
- Roofing materials and categories
- SKU management
- Supplier products
- Material images
- Units and quantities
- Warehouse locations
- Stock tracking
- Minimum/reorder levels
- Low stock notifications
- Material costing
- Supplier prices
- Material purchasing
- Purchase orders
- Approval statuses
- Project-related orders
- Supplier records
- Supplier ratings and contacts
- Purchase history
- Purchase order PDF generation
- Partial and full deliveries
- Goods receipt
- Stock-in and stock-out
- Damaged and returned stock
- Inventory corrections
- Stock movement audit trail
- Project material consumption
- Material usage reporting

### Integration Requirements

Project material requirements must link to material catalog entries.

A purchase order alone must not increase available stock.

Inventory should change when verified goods receipts or approved stock adjustments are recorded.

Stock consumed on a project must reduce available inventory through auditable movements.

Supplier purchasing and inventory costs must be available for authorized financial reporting.

---

## MODULE 13 — INVOICES & PAYMENTS

### Screens

- Invoices Dashboard
- Invoice List
- Create Invoice
- Edit Invoice
- Invoice Preview
- Invoice Details
- Record Payment
- Payment History
- Receivables / Aging Reports

### Features

- Invoice generation
- Invoice numbering
- Customer and project selection
- Import billable items
- Labor and material charges
- Deposits
- Milestone billing
- Discounts
- Taxes
- Payment terms
- Due dates
- Partial payments
- Multiple payments
- Payment methods
- Payment references
- Receipt attachments
- Paid/unpaid/overdue statuses
- Refunds and credits
- Payment reminders
- Customer invoice delivery
- PDF generation
- Outstanding balances
- Receivables aging
- Project financial summaries

### Integration Requirements

Invoices must link to the correct projects and customers.

Payments must update outstanding balances accurately.

Prevent duplicate payment recording.

Use Decimal-based financial calculations and appropriate transactions.

Partial payments, credits, and refunds must preserve financial history.

Financial dashboards must use authoritative invoice and payment records.

---

## MODULE 14 — REPORTS & ANALYTICS

### Screens

- Reports Dashboard
- Sales Reports
- Lead Conversion Reports
- Project Performance
- Crew Performance
- Financial Reports
- Custom Reports

### Features

- Revenue analytics
- Lead generation analytics
- Sales conversion
- Win/loss rates
- Sales representative performance
- Project completion rates
- Job profitability
- Estimate vs actual project costs
- Crew productivity
- Material spending
- Supplier performance
- Invoice totals
- Payment collections
- Outstanding receivables
- Net and gross profit reporting
- Revenue by job type
- Revenue by location
- Date filtering
- Chart visualization
- Drill-down reporting
- CSV/Excel/PDF exports
- Role-based financial visibility

### Integration Requirements

Reports must derive figures from the actual CRM database.

Financial terminology and calculations must be defined consistently.

Filters and totals must match across Dashboard, Projects, Invoices, and Reports.

Verify calculations with reproducible datasets.

---

# 8. SHARED FEATURES THAT MUST NOT BE FORGOTTEN

The 14 business modules are our primary delivery sequence, but additional shared platform functionality appears in our approved UI designs.

These features must be tracked and developed alongside their dependent modules rather than silently excluded.

## Communications

- Unified communication inbox
- Email messages
- SMS messages
- Call records
- Communication timeline
- Internal notes
- File attachments
- Message templates
- Assigned conversation owners
- Customer and project context
- Delivery states and errors

## Workflow Automation

- Trigger/action workflow builder
- Lead follow-up rules
- Appointment reminders
- Estimate follow-ups
- Contract reminders
- Project updates
- Payment reminders
- Warranty notifications
- Conditional branching
- Wait/delay actions
- Workflow activation and suspension
- Test mode
- Execution logs
- Duplicate-send prevention

## Notifications

- Real-time in-app notifications
- Read/unread state
- Notification preferences
- Assignment alerts
- Deadline alerts
- Overdue alerts
- Background processing

## System Administration

- Company branding
- User management
- Permissions
- Configurable statuses
- Roofing services
- Pricing catalogs
- Document templates
- Communication preferences
- Audit logs
- Integration settings

## Customer Access

Where approved for the final scope, provide a secure customer-facing portal for quotations, approvals, project status, photographs, invoices, and documents.

These shared systems should be incorporated into the module plan with explicit milestones and tests.

Third-party services requiring external credentials or paid subscriptions must be clearly marked as integration dependencies until verified.

---

# 9. MASTER FEATURE REGISTER

Create and maintain a central project file:

`docs/requirements/MASTER_FEATURE_REGISTER.md`

Track every feature using these columns:

| Field | Description |
|---|---|
| Feature ID | Unique identifier |
| Module | Owning module |
| Screen | UI screen name |
| Requirement | Exact expected behavior |
| UI Element | Relevant control or component |
| Backend Model | Database entity |
| API Endpoint | Connected backend operation |
| Permissions | Authorized roles |
| Dependencies | Other required modules |
| Implementation Status | Planned / In Progress / Connected / Tested / Accepted |
| Test Reference | Related test |
| Acceptance Result | Pass / Fail / Pending |

Every button, table operation, form, calculation, automation, and cross-module workflow must be represented.

Also maintain:

- Module dependency register
- API contract register
- Database schema documentation
- Known issues
- Test coverage report
- UI reference checklist
- Development progress log
- Deferred functionality register

Do not remove a requirement merely because it is difficult to implement.

If something cannot be completed yet, record why and what is required.

---

# 10. UI/UX DEVELOPMENT STANDARDS — REFERENCE-FAITHFUL DESIGN SYSTEM

The entire interface must feel like a cohesive, premium construction SaaS product and closely reproduce the **composition** of the provided dashboard screenshot. The actual CBR logo is mandatory. No generic rough scaffolding, unrelated page designs or randomly spacious cards.

## Design Tokens and Desktop Geometry

Define CSS variables/Tailwind theme tokens **once** (examples: navy `#082039`, orange `#FF7B20`, blue `#176BC1`, background `#F5F7FB`, white cards, dark text `#102743`). Match the user screenshot more precisely during visual QA; these tokens are starting values, not final proof of fidelity. Use predictable border radii (~10–16px), subtle borders/shadows, readable font weights, line-height, color contrast and icon sizing.

At the primary **1536×1024 viewport**, show the complete dashboard overview in one screen with no root-page scroll. Start with a ~220–240px sidebar, ~56–64px toolbar, ~12–16px compact panel gaps, and a content grid whose rows use available viewport height. Use CSS Grid/Flex ratios, not screenshot-sized absolute positioning; allow inner scroll for genuinely overflowing lists. Maintain a consistent alignment grid across sections. Avoid gratuitous oversized margins or cards that push key rows below the viewport.

Use CSS containment patterns such as `height: 100dvh`, `overflow: hidden` **only for the desktop app shell**, `min-height: 0`, `min-width: 0`, `overflow-y: auto` on designated inner panels, and responsive media queries. Verify keyboard focus, modals, popovers and toasts are never clipped. If content cannot reasonably fit at shorter desktop heights, gracefully enable contained scrolling rather than hiding information.

## Required Desktop Dashboard Layout

- **Left sidebar:** official CBR roof/full logo, clearly grouped business navigation, orange active item, appropriately sized icons, settings/help area, and its own scrolling when menu height exceeds viewport.
- **Top header:** search, notifications/alerts (only real or labeled pending), user avatar/name and accessible account actions; fixed/sticky and visually slim.
- **Row 1:** five compact KPI cards (leads, won deals, pipeline, projects, invoices) showing real values only once owning modules exist; unavailable values show clear pending/unavailable states.
- **Row 2:** leads/revenue chart, lead-source donut or alternative visualization, today's schedule; balanced heights and sensible responsive ratios.
- **Row 3:** recent leads table and active projects table; tightly aligned text, badges, compact rows, real navigation, inner overflow if necessary.
- **Row 4:** sales pipeline overview plus tasks/follow-ups; consistent card gutters and usable compact list rows.
- Use the source screenshot's proportions and density for desktop instead of arbitrary KPI stacking or one extra-long page. If a future data module is not available, keep the visual slot as a **clearly labeled upcoming integration/empty state** or hide it with an approved consistent layout—never claim fake sample figures are live.

## All Other Screens

Build each approved screen with the same app shell, grid, paddings and controls. List screens use a compact toolbar, quick filters, data grid with sticky headings when useful, pagination and responsive overflow. Create/edit forms can use natural/contained scrolling if needed; never compress a long form to unreadable size just to satisfy the Dashboard's single-screen rule. Reuse page headers, detail cards, tab systems, modal and drawer patterns. Follow the approved images for each business module.

## Shared Design Components

Provide reusable: DesktopShell, MobileShell, Sidebar, Header, Logo/Brand, Breadcrumbs, SearchInput, KpiCard, DataTable, Pagination, FormField, DatePicker, Calendar, Tabs, Badge, Kanban, ChartContainer, FileUpload, Modal, Drawer, Toast, ConfirmDialog, Skeleton, EmptyState, ErrorState, PermissionGate and responsive section layouts. Each component needs documented props, keyboard focus states, loading/error/disabled behavior and consistent tokens. Make shared components generic and keep module business behavior within the owning feature.

## Responsive Layout Contract

- **Desktop >=1280px and adequate height:** reference-faithful, viewport-constrained, no root dashboard scrolling at 1536×1024.
- **Small laptop/tablet ~1024–1279px:** compact navigation, fewer columns, collapsible areas, and controlled panel/section scroll. Do not clip content just to remove scrolling.
- **Tablet ~768–1023px:** drawer/rail navigation; two-column or stacked cards; clear navigation and inner data table overflow.
- **Mobile <=767px:** touch-friendly navigation, single column, stacked cards, natural vertical scrolling, responsive table alternative/inner horizontal scroll, no body horizontal overflow, visible floating action affordances only where useful.
- Check 1536×1024, 1440×900, 1366×768, 1280×800, 1024×768, 768×1024, 390×844 and 360×800, plus browser zoom and keyboard-only navigation.

## Smooth UX and Accessibility

- All visible controls must actually work or be explicitly identified as unavailable/pending.
- Inputs/menus use clear hover/active/focus/disabled/error states; keyboard accessible with semantic labels and focus return after dialogs.
- Use restrained transitions (about 120–200ms) and skeletons, not gratuitous scroll animation.
- No layout jumps on data loading; charts and tables have stable bounded dimensions.
- Prevent accidental destructive actions, handle validation and API failure, show success only after server confirmation.
- Use accessible tooltips when compact UI truncates longer labels; readable font minimums and contrast.
- Use correctly localized dates, times, currency and organization timezone.
- Ensure users can reach and interact with all fields/dialogs even when the desktop shell suppresses body scroll.

## Required Visual Acceptance for Every Milestone

1. Record reference image and viewport targets before writing JSX.
2. Implement one shared shell and consistent design tokens, not multiple unrelated shells.
3. Inspect actual desktop screenshot against the approved mockup: logo, sidebar width, header height, major grid composition, content height, card alignment, typography, vertical gaps, button sizes, charts and table density.
4. Check 1536×1024 root scroll height/width and confirm the dashboard fits one viewport, with inner scroll only where intended.
5. Check all responsive breakpoints, long text, empty/loading/error states, keyboard controls and mobile touch targets.
6. Run automated UI/component/E2E tests where available and browser/manual checks; fix all serious mismatches.
7. Record visual evidence/results in `docs/testing/` and request user approval before signing off.

**A backend test pass or TypeScript build alone is insufficient to approve UI/UX.**

---

# 11. API DEVELOPMENT STANDARDS

Each backend module must include:

- Database models
- Migrations
- Serializers
- Validation
- ViewSets or API views
- URL configuration
- Permission rules
- Service-layer operations
- Filtering
- Search
- Sorting
- Pagination
- Consistent error responses
- API documentation
- Automated tests

Use appropriate HTTP status codes.

Protect write operations from unauthorized users.

Validate data on the backend even when the frontend already validates the same fields.

Use transactions and idempotency controls for sensitive operations.

Never trust frontend totals, identifiers, or permission flags without server validation.

---

# 12. FRONTEND INTEGRATION STANDARDS

Every frontend feature must use a consistent typed API architecture.

Use shared API clients, typed requests/responses, and TanStack Query for appropriate server data.

Handle:

- Authentication errors
- Validation failures
- Network failures
- Loading states
- Empty datasets
- Request cancellation
- Data refresh
- Cache invalidation
- Successful mutations
- User notifications
- Permission restrictions

Do not maintain conflicting independent copies of the same backend state.

When an operation changes one module, all affected pages and charts must refresh or invalidate their related cached data.

---

# 13. CROSS-MODULE VERIFICATION

After implementing each new module, test all relevant previously completed connections.

Examples:

**Lead → Pipeline**

A lead created through the Leads page appears in the correct sales stage.

**Lead → Customer**

Converting a lead produces the correct customer relationship without losing its history.

**Customer → Property**

A property created for a customer appears in their profile.

**Property → Inspection**

A completed inspection appears on the relevant property record.

**Inspection → Estimate**

Roof measurements and findings can be reused in an estimate.

**Estimate → Contract**

Approved scope and pricing are preserved.

**Contract → Project**

An authorized signed contract produces the correct roofing project.

**Project → Crew**

Assignment appears in the project and crew schedule.

**Project → Materials**

Verified stock allocations are reflected in project and inventory records.

**Project → Invoice**

Billable items and contractual amounts are correctly associated.

**Invoice → Payment**

Recording payment updates the invoice balance and history.

**All Modules → Dashboard & Reports**

Statistics match the underlying business records.

Create automated integration tests for these flows.

---

# 14. QUALITY ASSURANCE

Perform testing at multiple levels.

## Backend

- Model tests
- Serializer validation
- API tests
- Role/permission tests
- Database relationship tests
- Financial calculation tests
- Transaction tests
- Integration tests

## Frontend

- Component tests
- Form validation tests
- Routing tests
- API integration tests
- Interactive table tests
- Responsive layout tests
- Loading and error-state tests

## End-to-End

Use Playwright to verify complete real-user workflows.

Examples:

1. Admin logs in and creates a lead.
2. Lead moves through the sales pipeline.
3. Lead becomes a customer.
4. Property and inspection are created.
5. Estimate is generated and approved.
6. Contract is authorized.
7. Project is created.
8. Crew is scheduled.
9. Materials are assigned.
10. Invoice is created.
11. Payment is recorded.
12. Dashboard and reports reflect the changes.

Tests must use predictable seed data.

Do not advance after unresolved critical failures.

---

# 15. SECURITY & PRODUCTION READINESS

The application must include:

- Secure authentication
- Role-based access control
- Organization-scoped database access
- Safe file uploads
- Input validation
- CSRF/CORS protections where applicable
- Security headers
- Rate limiting
- Audit logging
- Secrets stored in environment variables
- Appropriate password policies
- Secure session management
- Backup and recovery procedures
- Database migration strategy
- Production logging
- Application monitoring
- Secure deployment configuration

Never expose API keys or secrets in frontend code.

Do not use development-only security settings in production.

---

# 16. DEVELOPMENT WORKFLOW FOR WINDOWS VS CODE — CMD ONLY

The user manually builds in **Windows VS Code**, project root `C:\projects\CBR-Construction`. Always supply **CMD / Command Prompt** commands, never PowerShell. Preserve `backend/accounts` and all current working code and data.

1. Identify the *current* module, completed sub-milestones, and current error/output before providing code.
2. Review existing file paths and relevant contents before making an integration change. Never guess that a downloaded snippet was merged or installed correctly.
3. Present a short plan and **one small, verifiable milestone** or a tightly connected batch (usually 2–3 interactions per milestone) rather than delivering an unreviewable multi-module code dump.
4. For each new file: exact Windows path, purpose and **complete file contents**. For existing files: exact search anchor and replacement region, or a whole-file replacement clearly identified. **Never append a second full component** to the end of an existing file.
5. Commands use `cd /d C:\projects\CBR-Construction\...`, `.venv\Scripts\activate.bat`, `python manage.py ...`, and `npm ...`. Do not assume the virtual environment or terminal context persists across terminals.
6. Before editing a critical working file, make a local backup or use version control; do not send ZIP files. Changes should be focused and reversible.
7. First create/verify module folders, type contracts and data ownership, then backend models/services/APIs/permissions/tests, then frontend module/components/API/hook, then integration and QA.
8. Verify migrations against the **existing** PostgreSQL database safely. Never casually drop/recreate databases or edit applied migrations. Use a separate test database and non-production fixtures.
9. Run **backend** `python manage.py check`, module unit/API tests and migrations as relevant. **Frontend** `npm run lint`, `npm run build`, appropriate component tests and browser/E2E checks. Include visual screenshots at each major UI checkpoint.
10. Keep the server boot/login/logout/accounts/settings stable while improving the dashboard. After every change, run relevant auth and shared shell regression tests.
11. Request the user's actual CMD output/errors and screenshot where appropriate; fix regressions before advancing. Do not claim the user's environment passed an unrun command.
12. Update `docs/requirements/MASTER_FEATURE_REGISTER.md`, dependency register, milestone completion checklist and progress log.
13. Get user approval before moving to the next major module. Make the next recommended milestone explicit but do not begin it prematurely.

**Fast but controlled:** combine related code and checks where manageable, keep each module independently owned, and never sacrifice readability, UI quality, security or testability to move faster.

---

# 17. REQUIRED RESPONSE FORMAT DURING DEVELOPMENT

For **every milestone**, respond with:

**A. Current status:** project root, current module/sub-milestone, implemented/verified/pending, last actual test evidence, current blocker.  
**B. Scope and dependencies:** specific features/screens/controls, related modules and prerequisites, design reference/viewport.  
**C. Structure changes:** exact new/modified paths; verify no duplicate component, conflicting URL, domain logic or Django app label.  
**D. Backend implementation:** models, migrations, services, serializers, API routes, permissions, validation, security, tests; exact code when requested.  
**E. Frontend implementation:** feature-owned files, shared shell, reference-matched UI, real API hooks/types, interaction/empty/loading/error states, desktop fit and mobile layout.  
**F. CMD verification:** precise commands to run plus UI paths and browser actions, with expected pass/fail behavior.  
**G. Evidence checklist:** real command output, test counts, screenshots at desktop/mobile, API and PostgreSQL persistence, cross-module regression status.  
**H. Result/gate:** VERIFIED, IMPLEMENTED BUT UNVERIFIED, BLOCKED, or PENDING DEPENDENCY; identify the exact next step and request user confirmation.

**Do not** issue changes that are disconnected from the requested milestone. Don't repeat already verified setup. Never claim a future integration or an attractive preview is a production-complete module.

---

# 18. MODULE COMPLETION GATE — MUST PASS BEFORE NEXT MODULE

A module is only accepted when all required items are verified **using actual evidence**:

- [ ] Owns distinct backend app/frontend feature folders and integrates cleanly with shared code.
- [ ] All agreed pages, buttons, links, tabs, dialogs, searches, filters and UI controls are inventoried and functional or explicitly deferred.
- [ ] Models and migration relationships are correct; existing schema/data preserved.
- [ ] API routes, service logic, permissions, org isolation, validation and error responses are implemented and tested.
- [ ] Create/view/update/archive/delete as required persist correctly in PostgreSQL.
- [ ] Frontend uses real API data rather than invented production numbers.
- [ ] Forms, charts, tables, uploads, notifications and calculations work as required.
- [ ] Loading, empty, network-error, validation, permission and success states are complete.
- [ ] Relevant completed module workflows are integrated without re-keying or duplicated entities.
- [ ] Backend `check`, tests/migrations, and frontend lint/build/component tests actually passed.
- [ ] At least the module's primary real-user E2E workflow is exercised or separately marked as blocked with rationale.
- [ ] On **1536×1024 desktop**, the Dashboard fits within one viewport (no body scroll) and reflects reference composition; other pages follow matching shell/patterns with safe form scrolling.
- [ ] Laptop/tablet/mobile breakpoints tested; no unexpected horizontal scroll or clipping, no inaccessible keyboard focus, no unreadable tiny controls.
- [ ] Screenshot visual comparison performed: brand/logo, spacing, alignment, colors, typography, card/table/chart density.
- [ ] Security, regressions, known issues, dependency register, feature register and documentation updated.
- [ ] User has reviewed results and approved proceeding.

If a required feature is blocked by unfinished prerequisites, label it **pending** and keep an explicit dependency/test plan. Never silently count it complete. Aesthetic approval does not replace functional testing, and functional testing does not replace visual acceptance.

---

# 19. DEVELOPMENT ROADMAP

| Stage | Module | Development Focus |
|---|---|---|
| 0 | Foundation & Accounts | Existing setup and authentication; complete email/security/invites/permissions and shared responsive UI shell |
| 1 | Dashboard | Reference-faithful 1536×1024 single-viewport desktop dashboard + mobile layout; real KPIs, progressive integrations |
| 2 | Leads | Leads CRUD, assignment, filters, follow-ups |
| 3 | Sales Pipeline | Kanban board, deal stages, conversion |
| 4 | Customers | Customer database, profiles, relationships |
| 5 | Properties | Roof and property records, measurements, history |
| 6 | Appointments | Calendar, scheduling, reminders, assignments |
| 7 | Inspections | Inspection forms, photos, reports |
| 8 | Estimates | Pricing engine, material/labor quotes, proposals |
| 9 | Contracts | Agreements, approvals, signature integration |
| 10 | Projects | Workflows, tasks, schedules, costs, photos |
| 11 | Crews | Employee and team management, attendance, assignments |
| 12 | Materials & Orders | Inventory, suppliers, stock movements, purchasing |
| 13 | Invoices & Payments | Billing, deposits, payment records, balances |
| 14 | Reports & Analytics | Sales, operational, crew, and financial analytics |
| Final | System-Wide Acceptance | Shared automations, remaining integrations, full responsive/visual regression, security review, deployment |

Shared communications, automations, notifications, administration, and customer-facing functionality must be given explicit delivery tasks as their dependencies become available.

Do not leave shared features until the final stage if earlier modules need them.

---

# 20. FINAL DEFINITION OF SUCCESS

The final CBR Construction CRM must be a unified, maintainable, and professionally developed roofing business platform.

A legitimate end-to-end workflow must be possible:

1. A new roofing lead enters the CRM.
2. A sales representative contacts the customer.
3. An inspection is scheduled.
4. An inspector evaluates the roof.
5. An estimate is prepared using valid measurements and pricing.
6. The customer accepts the proposal.
7. A contract is completed.
8. A roofing project is created.
9. A project manager schedules the appropriate crew.
10. Materials are ordered and received.
11. Inventory usage and project costs are recorded.
12. Roofing work is completed.
13. The customer receives the invoice.
14. Payments are recorded.
15. The job is closed and warranty information retained.
16. All related Dashboard statistics and management reports update correctly.

No disconnected customer, duplicate property, inaccurate payment total, untraceable stock adjustment, unauthorized action, or broken workflow should be accepted as complete.

The application must use actual persisted data, valid relationships, stable APIs, consistent UI components, and tested business calculations.

---

# 21. NEXT DEVELOPMENT INSTRUCTION — CONTINUE THE EXISTING REPOSITORY

**Do not restart at Module 0 setup**; that foundation already exists. Do not treat the downloaded dashboard preview as accepted production work.

At the start of the next development session:

1. Confirm root: `C:\projects\CBR-Construction` and use **CMD**, not PowerShell.
2. Ask for or inspect the current `backend/`, `frontend/src/`, routes, `App.tsx`, `CrmSidebar`, `CrmHeader`, `Dashboard`, Account Settings and tests as needed. Do not demand irrelevant files or trust old code snippets over actual on-disk contents.
3. Run or ask user to run `npm run lint`, `npm run build` and relevant Django tests. The last dashboard integration had unused imports, so complete actual component wiring and resolve any compile/lint errors **before** continuing visual work.
4. Record/validate the modular folder map in Section 4, then create the shared responsive desktop/mobile shell in dedicated files. Keep existing `backend/accounts` unchanged unless a real feature requires it.
5. Make the dashboard faithfully match **`RoofPro CRM Dashboard Overview(1).png`** in CBR branding with the supplied `CBR Construction.png` logo. It must be a single viewport at **1536×1024**; tablet/mobile should be responsibly responsive and scrollable as needed.
6. Keep live Dashboard cards/data either API-backed or visibly marked unavailable/pending until owning business modules exist; preview data must be explicitly labeled and not mistaken for real company statistics.
7. Regression test register/login/Google login/link/logout/profile/company updates, permission boundaries and navigation after every shared shell change.
8. Then return to **unfinished Module 0 security/account features** (email verification, password recovery/change, invitations/roles/access controls, audit/rate limiting) and verify them before accepting Module 0 and moving to business Module 1, unless user specifically authorizes an isolated UI-only design milestone.
9. For each subsequent domain module: define its directory and owning tests, implement full backend/frontend/business workflows, connect all related modules, review desktop/mobile design, and pass its completion gate.

**First response to the user:** identify the *current repository checkpoint and immediate next verifiable step*. Do not dump the entire CRM at once. Obtain actual terminal output or screenshots before marking anything verified.

**Build professionally, keep the folder structure clean, match the approved desktop reference, support mobile properly, preserve working features, verify every step, and only advance when the user approves.**

---

# 22. DOCUMENT PRECEDENCE AND CHANGE CONTROL

If instructions conflict, prioritize: **(1)** current user instruction and latest observed repository/test state; **(2)** safety, security, data integrity and accessible usability; **(3)** this updated master prompt; **(4)** original module specifications preserved in Sections 6–9 and 11–20; **(5)** older assistant snippets. When the screenshot conflicts with dynamic content or accessibility, preserve functionality, use inner scrolling or responsive transformation, and clearly document the trade-off rather than silently clipping the UI.

The source master prompt's complete **14-module business scope, shared features, integrations, QA and end-to-end workflows remain binding**. Only the product naming, fixed-desktop/mobile UI contract, clean module structure, CMD workflow, milestone gates and current-state handling have been strengthened.
