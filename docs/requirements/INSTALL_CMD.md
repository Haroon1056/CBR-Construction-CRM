# CBR Construction CRM — Module 3C2 Workflow Hardening

**Windows CMD (`cmd.exe`) only.** This is a guarded, small follow-on to Module 3C1. **No ZIP, no database reset, no migration, no change to the fixed eight-column Pipeline or compact Dashboard/Leads layouts.**

## What changes

- Pipeline board cards now expose **two edit versions**: `updated_at` for the existing Lead and `opportunity_updated_at` for its optional Opportunity metadata.
- Modern Pipeline stage moves include the captured Lead version, so a card that was edited elsewhere cannot overwrite newer work even if its status still looks unchanged.
- Opportunity value and expected close date saves carry **both versions**. A stale value/date edit returns **409 Conflict** and makes no changes. The frontend refreshes and asks the user to review current values.
- Lead activity records before/after **estimated value** and **expected close date** values without copying contact PII into the change history.
- A **Create Follow-Up Task** link in Pipeline opens the **existing** Lead Details → Tasks tab for that exact Lead. No second task store or duplicate task API.
- Full Lead Details no longer offers Lost from the regular status dropdown. Closing/reopening Won/Lost belongs to Pipeline.
- Permissions, tenant isolation, archive rules and existing API routes remain unchanged.

**Compatibility note:** To preserve the 285 existing tests and older clients, the new version fields are accepted as **optional** by Django. The **updated Pipeline frontend always sends them**. Thus stale-write protection is guaranteed for upgraded Pipeline UI clients, not for hypothetical older API clients that omit the tokens. A future breaking API version can make them mandatory after other consumers are migrated.

## 1. Required individual files

Copy these to your Windows project exactly:

| Downloaded file | Exact destination |
|---|---|
| `APPLY_MODULE3C2_BACKEND.py` | `C:\projects\CBR-Construction\backend\APPLY_MODULE3C2_BACKEND.py` |
| `backend/apps/pipeline/test_workflow_versions.py` | `C:\projects\CBR-Construction\backend\apps\pipeline\test_workflow_versions.py` |
| `APPLY_MODULE3C2_FRONTEND.py` | `C:\projects\CBR-Construction\frontend\APPLY_MODULE3C2_FRONTEND.py` |

**Do not copy any older `views.py`, `LeadsWorkspace.tsx`, `LeadDetails.tsx`, `pipelineApi.ts`, or `SalesPipelineWorkspace.tsx`.** The two guarded scripts edit your current working files and first save timestamped backups.

## 2. Backend — apply and test

Stop Django (`Ctrl+C` or `Ctrl+Break` in the server window). Make your usual PostgreSQL development backup before changes. Then use CMD:

```bat
cd /d C:\projects\CBR-Construction\backend
.venv\Scripts\activate.bat

python APPLY_MODULE3C2_BACKEND.py
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test apps.pipeline.test_workflow_versions
python manage.py test apps.pipeline apps.leads
```

**Target: 15 new tests.** Previous Pipeline + Leads: 118; new total: **133**. These are **expected** results, not a claim that tests ran in your environment.

If these pass:

```bat
python manage.py test accounts apps.dashboard apps.leads apps.pipeline
```

**Target: 300 tests** (285 previous + 15 new).

If an installer prints `STOP`, do not force edits or restore an older base file. It has written nothing. Send the error and the affected file content so the script can be adjusted to your local revision.

## 3. Frontend — apply and verify

```bat
cd /d C:\projects\CBR-Construction\frontend
python APPLY_MODULE3C2_FRONTEND.py
npm run lint
npm run build
npm run dev
```

The script patches **only** these four existing files:

- `src\features\pipeline\pipelineApi.ts`
- `src\features\pipeline\SalesPipelineWorkspace.tsx`
- `src\features\leads\LeadsWorkspace.tsx`
- `src\features\leads\LeadDetails.tsx`

No new dependency, CSS replacement, Dashboard edit, or backend migration is required. TypeScript syntax parsing has been checked; **ESLint and full Vite build require your local Windows environment**.

## 4. Browser acceptance with disposable demo records

1. **Follow-up:** Pipeline → open a demo opportunity → **Create Follow-Up Task**. The exact Lead should open with the **Tasks** tab active. Create a sample follow-up and verify it appears in Leads Details; only one task should be created.
2. **Details freshness:** Open the *same demo opportunity* in two different browser sessions. Session A changes the estimated value and saves. Without refreshing, Session B tries to save its older value. Session B must get a conflict and **must not overwrite** A. Review the newly loaded value.
3. **Stage freshness:** With the same lead in two sessions, Session A edits its priority from Leads while the old Pipeline stage dialog is open in B. Confirming B's stale move should return **409**, leave the stage unchanged and prompt a refresh.
4. **History:** Change a demo opportunity's value and expected close date; inspect Leads → Activity. The record should capture the actual previous and new values.
5. **Won/Lost:** Regular Leads Details should no longer offer a Lost transition. The Pipeline still requires a Lost reason and controls closed-stage reopening.
6. **Cross-module:** Verify Pipeline Value and stage counts agree with Dashboard after valid changes. Refresh browser tabs when changes originate in a different browser; **real-time cross-browser push is not part of this module**.

## 5. Rollback (only if a problem occurs)

The scripts create `.before-module3c2.<timestamp>.bak` files **next to each changed source**. To see the actual names:

```bat
cd /d C:\projects\CBR-Construction\backend
 dir /b apps\pipeline\views.py.before-module3c2.*.bak

cd /d C:\projects\CBR-Construction\frontend
 dir /b src\features\pipeline\SalesPipelineWorkspace.tsx.before-module3c2.*.bak
```

If rollback is necessary, stop servers and restore **all files saved by the same run** using their real exact names (not literal `<timestamp>` text). This module makes no migrations, so none need reversing. Run `python manage.py check`, `npm run lint`, and `npm run build` afterward.
