# rMoney — Implementation Guide

## Overview

This guide describes the step-by-step sequence for building rMoney. Each phase produces a working, testable increment. Always work on a `feature/<name>` branch off `develop` and merge back when the phase is complete.

### Status Legend

| Marker | Meaning |
|---|---|
| `⬜ Not started` | Work has not begun |
| `🔄 In progress` | Currently being worked on |
| `✅ Complete` | Finished and verified |
| `⏸ Blocked` | Cannot proceed — dependency or decision pending |

---

## Prerequisites — Developer Machine Setup

**Status:** ✅ Complete

These are the only tools that must be installed globally on your computer. Everything else (Python packages, Node packages) stays inside the project folders and never touches the global system.

### Required (install once)

| Tool | Purpose | Where to get it |
|---|---|---|
| **Python 3.14** | Needed to create the backend virtual environment | [python.org/downloads](https://www.python.org/downloads/) |
| **Node.js LTS** | Needed to run Vue, Vite, and the Tauri build CLI | [nodejs.org](https://nodejs.org/) |
| **Rust (via rustup)** | Needed by Tauri to compile the native app wrapper at build time | [rustup.rs](https://rustup.rs/) |
| **Git** | Version control | [git-scm.com](https://git-scm.com/) |

### Usually already present (Windows)

| Tool | Notes |
|---|---|
| **WebView2 runtime** | Tauri uses Edge's WebView2 to render the app window. Pre-installed on Windows 11 and most Windows 10 machines. If missing, download from [microsoft.com/edge/webview2](https://developer.microsoft.com/microsoft-edge/webview2/) |

### Optional (only needed for Android builds)

| Tool | Notes |
|---|---|
| **Android Studio + Android SDK** | Only required when building the Android `.apk`. Large install — defer until Phase 17 |

### Verify your setup

After installing, confirm everything is available:

```powershell
python --version      # should show 3.14.x
node --version        # should show 20.x or higher (LTS)
npm --version         # comes with Node
rustc --version       # should show 1.7x or higher
cargo --version       # comes with Rust
git --version         # should show 2.x or higher
```

### What stays inside the project (never global)

- All Python packages (FastAPI, SQLAlchemy, etc.) → `backend/.venv/`
- PyInstaller and pip-tools → `backend/.venv/`
- Vue, Vite, Tailwind, Tauri CLI, etc. → `frontends/app-full/node_modules/`

---

## MVP — Proof of Concept

**Status:** ✅ Complete

**Goal**: The smallest possible working app that proves the full development → build → install cycle works end to end. No investment features, no import/export, no scheduler, no authentication. Just one bank account, the ability to record income and expense transactions, and a simple list view. Both the backend and frontend are packaged and installed as real native apps.

This phase is about learning the toolchain, not building features.

---

### MVP Step 1 — Backend

**Status:** ✅ Complete

1. Create `backend/` folder, set up Python virtual environment (`backend/.venv/`)
2. Install minimal dependencies: FastAPI, Uvicorn, SQLAlchemy 2.0, Pydantic v2
3. Create `backend/database.py` — SQLite engine, two tables only:
   - `accounts` (id, name, currency)
   - `transactions` (id, account_id, date, amount, type: income/expense, description)
4. Create `backend/main.py` with three endpoints:
   - `GET /accounts` — list all accounts
   - `GET /transactions` — list all transactions (newest first)
   - `POST /transactions` — add a new transaction
5. Seed one default account ("My Bank Account", EUR) on first run
6. Verify: run with `uvicorn backend.main:app`, open `http://localhost:8000/docs`, add a transaction manually via the Swagger UI

---

### MVP Step 2 — Package Backend as Single Executable

**Status:** ✅ Complete

1. Install PyInstaller into the venv
2. Write `packaging/backend.spec` — minimal spec bundling `main.py` and the SQLite database path
3. Run PyInstaller: `pyinstaller packaging/backend.spec`
4. Test the `.exe`: double-click it, confirm the API starts and the Swagger UI is reachable at `http://localhost:8000/docs`
5. Verify: the `.exe` runs on a machine with no Python installed

---

### MVP Step 3 — Frontend

**Status:** ✅ Complete

1. Scaffold a Vue 3 + Vite + TypeScript project in `frontends/app-full/`
2. Install Tailwind CSS and configure it (basic styling only — no shadcn-vue yet)
3. Build a single page with three elements:
   - A form: date, amount, type (Income / Expense dropdown), description → Submit button
   - A transaction list below the form showing all recorded transactions (newest first)
   - A running balance displayed above the list
4. Connect the form and list to the backend via `fetch` calls to `POST /transactions` and `GET /transactions`
5. Verify: `npm run dev` opens in the browser, transactions can be added and appear in the list

---

### MVP Step 4 — Wrap Frontend in Tauri

**Status:** ✅ Complete

1. Initialise Tauri v2 inside `frontends/app-full/` (`npm run tauri init`)
2. Configure `src-tauri/tauri.conf.json` with app name "rMoney", version "0.1.0"
3. Run `npm run tauri dev` — the app opens in its own native window (not a browser)
4. Build the installer: `npm run tauri build`
5. Install the generated `.exe` / `.msi` on Windows
6. Verify: rMoney appears in the Start Menu, opens in its own window, and works correctly

---

### MVP Step 5 — Run Both Together

**Status:** ✅ Complete

1. Start the backend `.exe` (packaged binary from MVP Step 2)
2. Open the installed Tauri frontend app
3. Add a few income and expense transactions
4. Confirm the balance updates correctly
5. Close both apps, reopen — confirm all transactions are still there (SQLite persisted correctly)
6. Uninstall the frontend via Add/Remove Programs; delete the backend `.exe`
7. Confirm nothing is left behind

**MVP complete.** You now understand the full development → build → install → uninstall cycle.

---

## Phase 0 — Project Scaffold

**Status:** ✅ Complete

**Goal**: A clean, version-controlled project skeleton that every future phase builds on.

1. Initialise git repository (`git init`) at the `rMoney/` root
2. Create the full folder structure as documented in `architecture.md`
3. Create `.gitignore` covering Python, Node, Tauri/Rust, PyInstaller, IDE, and sensitive files
4. Create a root `README.md` with a brief project description and links to `docs/`
5. Make the initial commit on `main`, then create and switch to `develop`

---

## Phase 1 — Backend Skeleton

**Status:** ✅ Complete

**Goal**: A running FastAPI server that starts cleanly, reads config, and responds to a health check.

1. Set up Python virtual environment (`backend/.venv/`) and install `pip-tools`
2. Create `requirements.in` with initial direct dependencies (FastAPI, Uvicorn, SQLAlchemy, Alembic, Pydantic v2, structlog)
3. Generate `requirements.txt` via `pip-compile` and sync the venv
4. Create `backend/main.py` — FastAPI app with a single `GET /health` endpoint
5. Create `backend/config.py` — reads `config.toml` from the app config directory; creates it with defaults on first run
6. Create `backend/database.py` — SQLAlchemy engine with WAL mode enabled, session factory
7. Verify: `uvicorn backend.main:app --reload` starts and `/health` returns `200 OK`

---

## Phase 2 — Database Models and Migrations

**Status:** ✅ Complete

**Goal**: All tables defined in code and applied to a real SQLite database via Alembic.

1. Configure Alembic (`alembic init`, point to `backend/database.py`)
2. Create SQLAlchemy models in `backend/models/` in dependency order:
   - `settings`, `accounts`, `payees`, `categories`, `envelopes`
   - `transactions`, `recurrences`
   - `plans`
   - `assets`, `asset_prices`, `dividend_events`
   - `portfolios`, `portfolio_memberships`, `investment_transactions`
   - `import_profiles`
3. Generate and apply the initial migration (`alembic revision --autogenerate`)
4. Verify: migration runs cleanly and all tables exist in the SQLite file

---

## Phase 3 — Finance Routers (Income & Expenses)

**Status:** ✅ Complete

**Goal**: Full CRUD API for the personal finance side of the app.

1. Implement routers and Pydantic schemas for:
   - Accounts
   - Payees
   - Categories and envelopes (`/envelopes` CRUD; hierarchy, deletion preview/cascade, and **default system envelopes** in Phase 15 — see Phase 15)
   - Transactions (create, read, update, delete, list with filters)
   - Recurrences (recurring transaction templates)
2. Implement budget plans router (recurring and one-off modes)
3. Write pytest tests for each router
4. Verify: all finance endpoints work via FastAPI's auto-generated docs (`/docs`)

---

## Phase 4 — Import / Export

**Status:** ✅ Complete

**Goal**: Users can move personal finance data in and out of rMoney.

1. Implement export endpoints (CSV and JSON) for transactions
2. Implement import service:
   - CSV column mapping with saved profiles (`import_profiles` table)
   - OFX/QFX parsing using `ofxparse` (bank statement import)
   - JSON round-trip import
   - Duplicate detection and dry-run preview
3. Write pytest tests for export and import
4. Verify: export → import round-trip produces identical data

---

## Phase 5 — Database Backup and Logging

**Status:** ✅ Complete

**Goal**: The app protects user data automatically and logs all activity.

1. Add `APScheduler` to `requirements.in`
2. Add daily backup APScheduler job — copies `.db` to `backups/` with timestamp, prunes files older than 30 days
3. Add manual backup endpoint
4. Configure `structlog` with daily rotating file handler, 30-day retention, redaction of sensitive fields
5. Expose log level as a configurable setting
6. Verify: backup files are created daily; logs rotate correctly

---

## Phase 6 — Authentication and Network Mode

**Status:** ✅ Complete

**Goal**: The backend can be accessed securely from other devices on the network.

1. Add `python-jose` to `requirements.in`
2. Implement login endpoint that issues a JWT token
3. Add token validation middleware — all endpoints require a valid token when network mode is enabled
4. Add network mode toggle to `config.toml` and Settings API
5. Resolve TLS approach (self-signed cert or LAN HTTP — see `architecture.md` TBD)
6. Verify: localhost mode works without a token; network mode rejects unauthenticated requests

---

## Phase 7 — PyInstaller Packaging (Backend)

**Status:** ✅ Complete

**Goal**: The backend ships as a single executable file.

1. Add PyInstaller to `requirements.in`
2. Update `packaging/backend.spec` — include all data files, `config.toml` logic, and Alembic migrations
3. Build and test the `.exe` on Windows
4. Verify: the packaged binary starts, runs migrations, serves the API, and shuts down cleanly

---

## Phase 8 — Frontend Skeleton (Vue + Tauri)

**Status:** ✅ Complete

**Goal**: A running Tauri app window that connects to the backend.

1. The Vue 3 + Vite + TypeScript + Tauri v2 project already exists in `frontends/app-full/` from the MVP
2. Install and configure shadcn-vue, Vue Router, Pinia, TanStack Query
3. Create page stubs: Dashboard, Finance, Budget, Settings
4. Create a Pinia settings store for backend URL (configurable)
5. Connect TanStack Query to the backend `/health` endpoint
6. Implement "Backend offline" banner — shown when the health check fails
7. Verify: `npm run tauri dev` opens a native window; health check status is displayed

---

## Phase 9 — First-Run Wizard

**Status:** ✅ Complete

**Goal**: New users are guided through setup before seeing any data.

1. Detect first run (no `config.toml` exists or `settings` table is empty)
2. Implement wizard steps: locale → base currency → data directory → network mode → confirm
3. Write chosen values to `config.toml` and the `settings` database table
4. Verify: wizard runs on first launch and is skippable/re-runnable from Settings

**Implemented:**
- `GET /wizard/status` — returns `{ completed: bool }` based on the `settings` table
- `POST /wizard/complete` — writes locale, base_currency, date_format, theme to the `settings` table; updates network_mode in config.toml
- `/wizard/` added to JWT middleware exempt paths (accessible before login)
- `WizardPage.vue` — full-screen 4-step wizard: Welcome → Language & Region → Base Currency → Access Mode → Done
- `stores/app.ts` — wizard completion state; fetched once on boot, stored in Pinia
- `App.vue` — watches wizard status, redirects to `/wizard` automatically if not completed
- Settings page — "Re-run setup wizard" button navigates back to `/wizard`
- 8 backend tests, all passing (136 total)

---

## Phase 10 — Dashboard Page

**Status:** ✅ Complete

**Goal**: Users see their personal finance position at a glance on launch.

1. Implement account balance summary (total per account, total in base currency)
2. Implement recent transactions list with quick-add button
3. Implement budget status — current month's actual spending vs plan per envelope (progress bars)
4. Implement upcoming items — recurring transactions due soon
5. Verify: dashboard loads and updates correctly with real backend data

**Implemented:**
- `GET /dashboard/` — single endpoint returning all dashboard data: account balances (income − expense aggregated in SQL), last 10 transactions with joined names, envelope budget status (planned vs spent this month), upcoming recurrences (next 14 days)
- `RecentTransactionOut.envelope_name` / `EnvelopeBudgetOut.envelope_name` use the envelope **display path** (e.g. `Home › Utilities`, or built-in **Undistributed income** / **General expenses**) — see Phase 15 / `services/envelope_hierarchy.py` and `services/default_envelopes.py`
- `schemas/dashboard.py` — `AccountBalanceOut`, `RecentTransactionOut`, `EnvelopeBudgetOut`, `UpcomingRecurrenceOut`, `DashboardOut`
- 18 new backend tests (154 total, all passing)
- `src/api/client.ts` — typed `apiGet` / `apiPost` helpers + all domain interfaces
- `src/components/QuickAddModal.vue` — animated slide-up modal with income/expense toggle, account picker, currency auto-fill, date, amount, and notes; invalidates dashboard query on success
- `DashboardPage.vue` — full implementation: account balance cards, budget progress bars (green/amber/red by usage %), upcoming recurrences with days-until colour-coding, recent transactions table (desktop) / card list (mobile), income/expense summary tiles; loading spinner, error state, empty states throughout; **Recent transactions** column visibility per Tailwind breakpoint (`md` / `lg` / `xl` or hidden) and **drag-to-reorder** column order via Settings → General (`stores/dashboardUi.ts`, localStorage); default order: Date, Envelope, Category, Notes / Payee, Account, Amount; visibility defaults: **Category** from desktop (`lg`), **Envelope** from tablet (`md`), other columns from tablet (`md`)

---

## Phase 11 — Finance Pages

**Status:** ✅ Complete

**Goal**: Users can fully manage income, expenses, accounts, and categories.

1. Transactions list with search, date range filter, and category filter
2. Transaction entry form (with payee autocomplete, category picker, envelope picker, account picker)
3. Recurring transactions management
4. Accounts management page
5. Categories and envelopes management (separate **Categories** and **Envelopes** tabs on Finance)
6. Budget plans page (recurring and one-off plan creation)
7. Budget vs actual report view

**Implemented:**
- `src/api/client.ts` — added `apiPatch`, `apiDelete` helpers; added `TransactionListOut`, `CategoryOut`, `EnvelopeOut` (`parent_id`, `display_path`, optional `system_role`), `PayeeOut`, `RecurrenceOut`, `PlanOut` interfaces; added `recurrence_id` field to `TransactionCreate`
- `src/components/ConfirmDialog.vue` — reusable animated confirm/delete dialog
- `src/components/TransactionFormModal.vue` — full create/edit form: income/expense toggle, amount + currency auto-fill from account, account select, date, payee datalist autocomplete (creates new payee on-the-fly if name not found), category (filtered by transaction type), envelope picker (**tree order**, indented options via `flattenEnvelopesTree` / `indentedEnvelopeOptionLabel`; API applies default envelope when “none” selected), notes, recurrence link; posts via `useMutation` and invalidates `transactions` + `dashboard` caches
- `src/components/AccountFormModal.vue` — create/edit account: name, type (bank/cash/credit/savings/investment/other), 3-letter currency, description
- `src/components/CategoryFormModal.vue` — create/edit category: name, income/expense type toggle
- `src/components/EnvelopeFormModal.vue` — create/edit envelope: optional **parent** (top-level or any non-descendant envelope) + **name**; receives full `envelopes` list from Finance page
- `src/components/RecurrenceFormModal.vue` — create/edit recurrence: frequency (daily/weekly/monthly/yearly), next due date, optional end date
- `src/components/PlanFormModal.vue` — create/edit budget plan: name, recurring/one-off toggle, period (week/month/quarter/year), amount, optional envelope (**tree order**, indented select) & category, start/end dates
- `src/pages/FinancePage.vue` — full 5-tab implementation (tab bar: `type="button"`, `setFinanceTab`, `min-h-0` + sticky header + `flex-wrap` on narrow widths; Lucide **`Tag` imported as `TagIcon`** to avoid template/component name clashes; **`envelopesTree`** from **`flattenEnvelopesTree`** for the **Envelopes** tab — parent/child order, siblings A–Z by name, indented rows):
  - **Transactions**: search by notes, filter by type/account/date range, paginated table (20/page with prev/next), edit/delete per row
  - **Accounts**: table with type/currency/active-status toggle (enable/disable without delete), edit/delete
  - **Categories**: list with add/edit/delete, colour-coded by income/expense type
  - **Envelopes**: hierarchical list (`FolderTree` tab icon), tree order with local segment labels + indent; user rows: **delete** previews subtree via API + **`ConfirmDialog`**; **Built-in** system rows (no delete)
  - **Recurring**: table of recurrences with frequency/next-due/end-date, edit/delete
- `src/pages/BudgetPage.vue` — full 2-tab implementation:
  - **Plans**: plans grouped in **envelope tree order** with indented headers (`envelopeTreeSegment`); type/period/amount/start date; add/edit/delete
  - **vs Actual**: current-month envelope budget table — planned, spent, remaining, % progress bar (green/amber/red); rows ordered like the envelope tree with indent; totals row at the bottom

---

## Phase 12 — Settings and Import/Export Pages

**Status:** ✅ Complete

**Goal**: All app configuration and data management is accessible from one place.

1. General settings (base currency, locale, theme, dark mode toggle)
2. Backend connection settings (URL, network mode, password)
3. Data directory picker and manual backup trigger
4. Export buttons (CSV and JSON for transactions)
5. Import wizard (file picker, format detection, column mapping, dry-run preview, confirm)
6. App version display
7. Log folder shortcut

**Implemented:**
- `backend/schemas/app_settings.py` — `AppSettingOut`, `AppSettingUpdate`, `BackendInfoOut` schemas
- `backend/routers/app_settings.py` — `GET /settings/` (user preferences from DB), `PATCH /settings/` (update currency/locale/date_format/theme), `GET /settings/info` (read-only system info: version, db_path, backup_dir, log_dir, network_mode); `/settings/info` added to JWT middleware exempt list
- `backend/main.py` — registered `app_settings` router
- `src/api/client.ts` — added `apiUpload` (multipart file upload), `getBaseUrl` export; added `AppSettingOut`, `BackendInfoOut`, `BackupOut`, `BackupListItem`, `CsvColumnMapping`, `ImportRowError`, `ImportPreviewOut`, `ImportResultOut` interfaces
- `src/pages/SettingsPage.vue` — full 4-tab rewrite:
  - **General**: base currency input, locale select, date format select, light/system/dark theme toggle; saves via `PATCH /settings/`, shows save confirmation
  - **Data**: backup section (trigger `POST /backup/`, shows result + lists last 5 backups with size/date); export section (direct download links for `/export/transactions.csv` and `/export/transactions.json`); multi-step import wizard:
    - Step 1: file picker — supports CSV, OFX/QFX, JSON; auto-detects format from extension
    - Step 2: CSV column mapping (account, currency, date/amount columns auto-guessed from headers, type column, income value, notes/payee columns); OFX/JSON show account + currency selectors
    - Step 3: dry-run preview — summary pills (total/valid/duplicate/invalid), parse error list, scrollable table of first 10 valid rows
    - Step 4: confirm import (calls `/import/transactions/confirm`) → success message with inserted/skipped counts; invalidates transactions + dashboard query caches
  - **Connection**: backend URL input with save/reset (existing functionality, preserved)
  - **About**: backend version, network mode status, file paths (database/backups/logs) each with a one-click copy-to-clipboard button

---

## Phase 13 — Tauri Packaging (Frontend)

**Status:** ✅ Complete

**Goal**: The frontend ships as a native installable app on all target platforms, with in-app update notifications.

1. ✅ Configure `src-tauri/tauri.conf.json` — proper `identifier` (`com.rmoney.desktop`), `publisher`, `copyright`, `category`, window dimensions, NSIS + WiX Windows installer config, macOS + Linux bundle config.
2. ✅ Generate custom app icon — a 1024×1024 rMoney icon (indigo background, white R + trend arrow) regenerated into all required sizes via `tauri icon` (Windows ICO/APPX, macOS ICNS, iOS PNG, Android mipmap sets).
3. ✅ Update `Cargo.toml` — package `name` (`rmoney`), `description`, `authors`, `repository`.
4. ✅ NSIS uninstall hook — `src-tauri/nsis/uninstall.nsh` with `NSIS_HOOK_PREUNINSTALL` macro; prompts user before deleting `%APPDATA%\rMoney` on uninstall. Referenced via `bundle.windows.nsis.installerHooks`.
5. ✅ Windows build verified — `npm run tauri build` produced:
   - `target/release/bundle/msi/rMoney_0.1.0_x64_en-US.msi` (WiX installer)
   - `target/release/bundle/nsis/rMoney_0.1.0_x64-setup.exe` (NSIS installer)
6. ⏳ Android build — prerequisites documented in `docs/android-build.md`; requires Android Studio + SDK + NDK + Rust Android targets. Run `npm run tauri android init` once the SDK is available. Android app connects to a backend on the local network (no bundled backend in v1.0).
7. ✅ GitHub Releases API URL set in `frontends/app-full/src/composables/useUpdateCheck.ts` — `https://api.github.com/repos/Aitzgorri/rMoney/releases/latest`

**Key files changed:**
- `src-tauri/tauri.conf.json` — complete production configuration
- `src-tauri/Cargo.toml` — package metadata updated
- `src-tauri/icons/` — all icon sizes regenerated from custom 1024×1024 source (`icon-source.png`)
- `src-tauri/nsis/uninstall.nsh` — NSIS uninstall hook with data-cleanup prompt
- `docs/android-build.md` — Android build prerequisites and step-by-step guide

**Update mechanism (already implemented in previous step):**

The app uses an in-app notification approach — no code signing, no auto-install, works on all platforms:
- `src/composables/useUpdateCheck.ts` — fetches `https://api.github.com/repos/Aitzgorri/rMoney/releases/latest`, compares semver with the current version, returns `{ available, latestVersion, releaseUrl }`; errors are silently ignored
- `src/stores/app.ts` — `checkUpdate(currentVersion)` (called once per session after the first successful health ping), `dismissUpdate()`; state: `updateAvailable`, `latestVersion`, `releaseUrl`, `updateDismissed`
- `src/layouts/AppLayout.vue` — dismissible amber banner below the offline banner: shows "rMoney v{x} is available — Download"; clicking Download opens the GitHub release in the system browser (via `tauri-plugin-opener` in Tauri, `window.open` in browser dev mode)
- `tauri-plugin-opener` — registered in `Cargo.toml`, `lib.rs`, `capabilities/default.json`, and `package.json`; enables opening external URLs in the system browser from within the Tauri webview

---

## Phase 14 — End-to-End Testing and Polish

**Status:** ✅ Complete

**Goal**: The full app works reliably as an integrated system before v1.0 release.

1. ✅ Write Playwright E2E tests for critical user flows (add transaction, view dashboard, import CSV) — 49/49 passing
2. ⬜ Test the full install → first-run → use → uninstall cycle on a clean machine (manual, deferred to release)
3. ✅ Performance review: backend seed script `backend/scripts/seed_perf.py` benchmarks key queries on large datasets
4. ✅ Accessibility review: ARIA attributes, keyboard navigation, screen reader support, automated axe-core checks
5. ✅ Final UX review: form validation, destructive action confirmations, error surfacing, reactive bug fixes

---

## Phase 15 — Enhancements

**Status:** 🔄 In progress — items **1–4** implemented; item **5** (Dashboard transaction modal parity with Finance) pending

**Goal**: Specify needed features in detail

**Assumptions**: Implement in a **feature branch** (this repo: `feature/…`), then merge to `develop`.

1. ✅ **Hierarchical envelopes** — implemented as below.

**Behaviour**

- Each envelope may have an optional **parent** (`parent_id` → `envelopes.id`). Names are unique **per parent** (roots: unique among top-level; children: unique among siblings).
- **Deleting a parent removes its whole subtree** (all descendant envelopes). The UI must **confirm** after showing which envelopes will be deleted (`display_path` list). Leaf envelopes delete with a simple confirm.
- API `GET/POST/PATCH /envelopes` responses include `parent_id` and computed **`display_path`**. List order is by `display_path` (case-insensitive). PATCH accepts `parent_id: null` to move an envelope to the top level.
- **`GET /envelopes/{id}/deletion-impact`** — returns `{ envelopes: [{ id, display_path }] }` for the envelope and every descendant (sorted by path) so the client can build the confirmation message.
- **`DELETE /envelopes/{id}`** — allowed for a **leaf** only. If the envelope has sub-envelopes, returns **409** unless **`?cascade_subenvelopes=true`**, in which case the backend deletes the subtree in leaf-first order (FK-safe). Transactions/plans keep amounts; `envelope_id` is cleared per existing FK rules.
- Dashboard `envelope_name` fields use the same display path for recent transactions and budget rows (including built-in default envelope names).
- **Default routing (Phase 15 item 2):** `POST`/`PATCH` `/transactions/` and confirmed **import** assign **Undistributed income** or **General expenses** when `envelope_id` is omitted or null, by transaction type.

**Backend**

- `models/finance.py` — `Envelope.parent_id`, `parent` / `children` relationships; partial unique indexes on SQLite (root name; parent+name for children).
- `schemas/envelopes.py` — `EnvelopeCreate` / `EnvelopeUpdate` / `EnvelopeOut` (includes optional **`system_role`** on output); `EnvelopeDeletionItem` / `EnvelopeDeletionImpactOut` for the deletion preview.
- `routers/envelopes.py` — validation, cycle prevention, deletion-impact, cascade delete; **system** rows: no delete (409), no non-null parent (400); `EnvelopeOut.system_role`.
- `services/envelope_hierarchy.py` — `envelope_display_path`, descendants, subtree IDs, **post-order delete order**, deletion-impact list.
- `routers/dashboard.py` — uses `envelope_display_path` for joined names.
- `Envelope.system_role` (nullable, partial unique index) — `undistributed_income` / `general_expenses` for built-in roots.
- `services/default_envelopes.py` — `get_default_envelope_ids`, `resolve_transaction_envelope_id`, `backfill_null_transaction_envelopes`; `main.py` lifespan runs backfill after migrations.
- `routers/transactions.py` — assigns default envelope when `envelope_id` is null on create; on patch, fills null after merge.
- `services/import_export.py` — `confirm_import` resolves null `envelope_id` like POST transactions.
- Alembic: `a1b2c3d4e5f6_envelope_parent_hierarchy.py`, `b2c3d4e5f6a7_default_envelope_system_role.py`.

**Frontend**

- `src/api/client.ts` — `EnvelopeOut` (`parent_id`, **`display_path` optional**, **`system_role` optional**); `EnvelopeDeletionImpactOut` / `EnvelopeDeletionItem` for `GET …/deletion-impact`.
- `src/utils/envelopes.ts` — **`flattenEnvelopesTree`** (depth-first, siblings A–Z by **local name**); **`envelopeTreeSegment`** for indented row text; **`indentedEnvelopeOptionLabel`** / **`parentEnvelopeChoicesTree`** for modal `<select>`s; **`orderEnvelopeBudgetRows`** for budget tables + dashboard widget; **`envelopeLabel`** for full display path (transaction column, delete copy, aria).
- `FinancePage.vue` — **Envelopes** tab: tree list with **`envelopeTreeSegment`** + indent; **Transactions** table: **Category** column shows category name only; **Envelope** column uses **`envelopeLabel`** (display path); **Built-in** label instead of delete when `system_role` is set; **`requestDeleteEnvelope`** (subtree **`ConfirmDialog`**, cascade delete when needed) only for non-system rows.
- `ConfirmDialog.vue` — optional **`title`** prop; message uses **`whitespace-pre-line`** so multi-line deletion lists render correctly.
- `EnvelopeFormModal.vue`, `TransactionFormModal.vue`, `PlanFormModal.vue` — envelope/parent `<select>`s use **`flattenEnvelopesTree`** + **`indentedEnvelopeOptionLabel`** (NBSP indent); **`BudgetPage.vue`** plan groups and vs-actual table use tree order + indent.
- `AppLayout.vue` — `min-h-0` on the main column / `<main>` so nested routes (Finance, Dashboard) get a bounded height and content is visible.
- `DashboardPage.vue` — safe budget `percent_used`, header/contrast, **`v-else`** when the dashboard query is idle; loads **`/envelopes/`** so the budget widget matches Finance tree order/indent.
- E2E: `tests/e2e/fixtures/api-mocks.ts` — `MOCK_ENVELOPES` includes built-in rows with `system_role`; `GET …/deletion-impact` returns `{ envelopes: [...] }`.
- Tests: `backend/tests/test_envelopes.py` — hierarchy + system-envelope rules; `backend/tests/test_transactions.py` / `test_dashboard.py` — default envelope assignment; `backend/tests/conftest.py` — seeds system envelopes per test client session.

2. ✅ **Default envelopes** — implemented as below.
   - Two **system** root envelopes (``system_role`` on ``envelopes``): **Undistributed income** (`undistributed_income`) and **General expenses** (`general_expenses`). Created on app startup (after migrations) via ``services/default_envelopes.py``; pytest seeds the same rows in the test client fixture.
   - **POST/PATCH** ``/transactions/``: if ``envelope_id`` is omitted or null, it is set to the matching system envelope by transaction **type** (income → undistributed, expense → general). Import confirm path uses the same rule.
   - **Startup backfill**: existing rows with ``envelope_id IS NULL`` are updated to the appropriate default.
   - **DELETE** a system envelope → **409**; **PATCH** ``parent_id`` to non-null on a system envelope → **400** (must stay top-level). Names may still be patched.
   - **Frontend**: ``EnvelopeOut.system_role``; Finance Envelopes list shows **Built-in** instead of delete for system rows.
3. ✅ **Category vs envelope column labels** — Any UI column titled **Category** shows the transaction’s **category** only (never the envelope as a fallback). **Envelope** is a separate column where needed.
   - **`FinancePage.vue`** (transactions tab): replaced combined category/envelope cell with **`transactionCategoryLabel`** + **`transactionEnvelopeLabel`**; added **Envelope** column (`lg+`).
   - **`DashboardPage.vue`** (recent transactions table): **Category** uses `category_name` only; **Envelope** uses `envelope_name` (API display path). Column breakpoints and **column order** are user-configurable (Settings → General); default order: Date, Envelope, Category, Notes, Account, Amount; visibility defaults: Category from `lg`, Envelope from `md`.
4. ✅ **Account transfers** — `TransactionType.transfer` with `counterparty_account_id` (same currency as both accounts). One row: money leaves `account_id`, arrives at counterparty. Balances and list/export treat transfers on both sides; envelopes stay unset. UI: **Transfer** next to Income/Expense in `TransactionFormModal.vue` and `QuickAddModal.vue`; Finance table and dashboard recent tx show `From → To` and `↔` amount styling.
5. In Dashboard page align the new transaction modal to have same form as the modal in Finance page

---

## Phase 16 — First Release v1.1

**Status:** ⬜ Not started

1. Merge `develop` → `release/1.1.0` branch
2. Bump version numbers in backend and frontend to `1.1.0`
3. Final build of backend `.exe` and frontend installers
4. Create git tag `v1.1.0` and merge to `main`
5. Publish release with installer files attached

---

## Post v1.0 — Investment Features

These phases are planned for after the v1.0 personal finance release.

---

### Post v1.0 — Phase A: Investment Backend

**Goal**: Full API for portfolios, assets, and investment transactions.

1. Implement routers and schemas for:
   - Assets (stocks, crypto, cash — with `asset_type`)
   - Portfolios (hierarchical, self-referencing)
   - Portfolio memberships (many-to-many asset ↔ portfolio)
   - Investment transactions (buy/sell/transfer with fees and portfolio assignments)
2. Write pytest tests for each router
3. Verify: portfolio tree and investment transaction endpoints work correctly

---

### Post v1.0 — Phase B: Market Data Service

**Goal**: Automatic price, dividend, and FX rate updates running on a schedule.

1. Add `yfinance`, `httpx` to `requirements.in` (APScheduler already present from Phase 5)
2. Create `backend/services/market_data.py`:
   - Fetch stock prices and dividend events via `yfinance`
   - Fetch crypto prices via CoinGecko REST API (using `httpx`)
   - Fetch FX rates via `yfinance`
   - Mark prices as stale on fetch failure; never crash the scheduler
3. Add market data job to the existing APScheduler in `backend/scheduler.py`
4. Add manual "refresh now" endpoint
5. Verify: prices update on schedule; stale flag set correctly when API is unavailable

---

### Post v1.0 — Phase C: Investment Pages

**Goal**: Users can manage portfolios and track investment performance.

1. Add Investment page stub to the frontend navigation
2. Portfolio tree view (hierarchical, collapsible)
3. Asset list with live prices, stale indicators, and day change
4. Investment transaction entry (buy/sell/transfer with portfolio assignment)
5. Portfolio performance charts (ECharts — value over time, allocation breakdown)
6. Dividend calendar view
7. Asset detail page (price history chart, dividend history)
8. Extend Dashboard with: portfolio value summary, price update status, dividend pay dates
9. Extend Import wizard with: investment transaction import (brokerage trade history)
10. Extend Export with: investment history CSV/JSON
