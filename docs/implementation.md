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

**Layout shell (maintained with routing fixes):** `style.css` — `#app` uses `display: flex; flex-direction: column; min-height: 0` with full viewport height. `App.vue` uses a plain **`<RouterView />`** inside a flex column (no root `v-slot` / `<component :is>` — that avoided stale instances after many navigations). **`AppLayout`** root includes **`flex-1 min-w-0 flex-row`**; **`WizardPage`** root includes **`flex-1 min-w-0 min-h-screen`**. **`AppLayout`** nested `RouterView` uses **`v-slot` + `<component :is="Component" :key="route.fullPath">`** so each child route remounts cleanly. Full-height pages use `flex flex-col flex-1 min-h-0` on their roots and `min-h-0` on inner scroll areas.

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
3. Implement budget status — current month's actual spending vs plan per envelope (dashboard uses **usage dots** vs plan; Finance **vs Actual** retains **progress bars**)
4. Implement upcoming items — recurring transactions due soon
5. Verify: dashboard loads and updates correctly with real backend data

**Implemented:**
- `GET /dashboard/` — single endpoint returning all dashboard data: account balances (income − expense aggregated in SQL), last 10 transactions with joined names, envelope budget rows (planned overlap, period **spent**, **`usage_basis`** = opening at period start + in-period income and envelope transfers in, **`percent_used`** = spent ÷ basis when basis > 0 else 100% if spent > 0), upcoming recurrences (next 14 days); `services/envelope_period_usage.py`
- `RecentTransactionOut.envelope_name` / `EnvelopeBudgetOut.envelope_name` use the envelope **display path** (e.g. `Home › Utilities`, or built-in **Undistributed income** / **General expenses**) — see Phase 15 / `services/envelope_hierarchy.py` and `services/default_envelopes.py`
- `schemas/dashboard.py` — `AccountBalanceOut`, `RecentTransactionOut`, `EnvelopeBudgetOut` (**`usage_basis`**, **`percent_used`**), `UpcomingRecurrenceOut`, `DashboardOut`
- 18 new backend tests (154 total, all passing)
- `src/api/client.ts` — typed `apiGet` / `apiPost` helpers + all domain interfaces
- `TransactionFormModal.vue` on the dashboard — same add/edit transaction flow as Finance (income / expense / transfer, payee, category, envelope, recurrence); invalidates dashboard and transactions queries on success
- `DashboardPage.vue` — **Envelopes** widget (plan through `planning_period_end`, used / rolled balance per row with **usage dot** from `GET /settings/` → `envelope_usage_dot_rules`, optional per-day remaining, tree collapse, footer totals for visible rows, gear modal); upcoming recurrences; recent transactions table (desktop) / card list (mobile); income/expense summary tiles; loading spinner, error state, empty states; **no** account balance cards on the dashboard (accounts still fetched for the transaction modal); **Recent transactions** column visibility per Tailwind breakpoint (`md` / `lg` / `xl` or hidden) and **drag-to-reorder** column order via Settings → General (`stores/dashboardUi.ts`, localStorage); **envelope usage dot** rules editor under Settings → General; `utils/envelopeUsageDot.ts`; envelope widget prefs: `stores/dashboardEnvelopeWidget.ts` + `DashboardEnvelopeSettingsModal.vue`; helpers `inclusiveCalendarDaysThrough`, `envelopeRowHiddenByCollapsedAncestor`, `envelopeBudgetRowHasDescendantInRows` in `utils/envelopes.ts`

---

## Phase 11 — Finance Pages

**Status:** ✅ Complete

**Goal**: Users can fully manage income, expenses, accounts, and categories.

1. Transactions list with search, date range filter, and category filter
2. Transaction entry form (with payee autocomplete, category picker, envelope picker, account picker)
3. Recurring transactions management
4. Accounts management page
5. Categories and envelopes management (separate **Categories** and **Envelopes** tabs on Finance)
6. ~~Budget plans page~~ / ~~Budget vs actual on Finance~~ — envelope and category budgeting moved to dedicated routes in **Phase 15** (`/budget`, `/category-budget`); legacy **Plans** UI may still exist in API/modals where linked from other flows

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
- `src/pages/BudgetPage.vue` — **Envelope budget** (Phase 15): **Worksheet** tab — `GET/PUT /envelope-budget/sheet`; income rows + hierarchical expense lines (structural groups, preorder, collapse); autosave; **vs Actual** tab — planning-period envelope table (planned / spent / remaining / progress) from dashboard slice + period transactions; worksheet transaction chevron is **per expense row** (same envelope can appear on multiple lines; expansion state keyed by row index, remapped by stable `id` on reorder/save). **TanStack Query:** show worksheet when cached **`data` (`sheet`) exists**, not only when `isLoading` is false (avoids a stuck “Loading…” after route changes while refetching); `flush: 'sync'` on the sheet → local rows watcher; optional `onMounted` hydration from `queryClient.getQueryData` if `sheet` is still unset. **`CategoryBudgetPage.vue`** — entries list uses the same **data-first** loading pattern and `flush: 'sync'` on the entries watcher.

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
- `backend/schemas/app_settings.py` — `AppSettingOut`, `AppSettingUpdate`, `BackendInfoOut` schemas; **`envelope_usage_dot_rules`** on out/update (nested bands + negative-balance color)
- `backend/schemas/envelope_usage_dot.py` — Pydantic rules, defaults (≤80% **emerald**, (80%, 100%] **orange**, catch-all **red**), `parse_envelope_usage_dot_rules` fallback
- `backend/routers/app_settings.py` — `GET /settings/` (user preferences from DB), `PATCH /settings/` (update currency/locale/date_format/theme/**planning_period_start_day**/**envelope_usage_dot_rules**), `GET /settings/info` (read-only system info: version, db_path, backup_dir, log_dir, network_mode); `/settings/info` added to JWT middleware exempt list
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
7. ✅ GitHub Releases API URL set in `frontends/app-full/src/composables/useUpdateCheck.ts` — `https://api.github.com/repos/Aitzgorri/rMoney_cursor/releases/latest`

**Key files changed:**
- `src-tauri/tauri.conf.json` — complete production configuration
- `src-tauri/Cargo.toml` — package metadata updated
- `src-tauri/icons/` — all icon sizes regenerated from custom 1024×1024 source (`icon-source.png`)
- `src-tauri/nsis/uninstall.nsh` — NSIS uninstall hook with data-cleanup prompt
- `docs/android-build.md` — Android build prerequisites and step-by-step guide

**Update mechanism (already implemented in previous step):**

The app uses an in-app notification approach — no code signing, no auto-install, works on all platforms:
- `src/composables/useUpdateCheck.ts` — fetches `https://api.github.com/repos/Aitzgorri/rMoney_cursor/releases/latest`, compares semver with the current version, returns `{ available, latestVersion, releaseUrl }`; errors are silently ignored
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

**Status:** ✅ Complete — items **1–13** implemented (see [`user-stories.md`](user-stories.md))

**Goal**: Specify needed features in detail

**Assumptions**: Implement in a **feature branch** (this repo: `feature/…`), then merge to `develop`.

**Detailed user stories** (name, description, behaviour, implementation notes): **[`docs/user-stories.md`](user-stories.md)** — section *Phase 15 — Enhancements*. Keep that file’s **Table of contents** updated whenever stories are added or renamed.

**Summary checklist**

1. ✅ Hierarchical envelopes  
2. ✅ Default envelopes  
3. ✅ Category vs envelope column labels  
4. ✅ Account transfers  
5. ✅ Dashboard transaction modal parity with Finance page (`TransactionFormModal` + edit from recent list)  
6. ✅ Same category names for income and expense (`UNIQUE(name, type)` + Alembic `2eb6678bcc4b`; 409 only for duplicate name **within** the same type)
7. ✅ Category indentation / subcategories (`parent_id`, partial uniques, `display_path`, deletion cascade + `GET /categories/{id}/deletion-impact`; Alembic `f8a9b0c1d2e3`)
8. ✅ Income and expense categories in **two columns** on Finance → Categories (`md:grid-cols-2`, stacked on small viewports)
9. ✅ Default example categories on **empty** DB at startup (`services/default_categories.py`, `main._ensure_default_categories_db` after envelopes)
10. ✅ Envelope crediting — `TransactionType.envelope_transfer`, `source_envelope_id`, **`account_id` null** on envelope-only rows, `services/envelope_balance.py`, `EnvelopeOut.available_balance` (may be negative; transfers not blocked by low balance), `GET /transactions/?envelope_id=` matches source or destination; Alembic `g0a1b2c3d4e5`, `i0j1k2l3m4n5` — [`user-stories.md`](user-stories.md) story 10
11. ✅ Planning / reporting time period — `settings.planning_period_start_day`, `services/planning_period.py`, `GET /dashboard/` period bounds + docs; Alembic `h0b1c2d3e4f5` — story 11
12. ✅ Dashboard update (envelope widget, settings modal, collapse, totals) — story 12
13. ✅ Budgeting — dual surfaces: **category** budget (`/category-budget`, API `/category-budget/*`) and **envelope** worksheet (`/budget`, `/envelope-budget/*`); publish to recurring income / monthly envelope transfers — story 13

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
