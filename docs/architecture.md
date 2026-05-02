# rMoney - Technical Architecture

## Overview

A **local-first** personal finance and investment tracking app. The Python backend runs as a standalone executable exposing a REST API. The Vue + Tauri frontend is a separate native installable application that connects to the backend. Backend and frontend are fully independent modules — either can be replaced or extended without affecting the other.

---

## Architecture Diagram

```mermaid
flowchart TD
    subgraph frontend ["Frontend (Tauri Native App)"]
        TauriApp["Vue 3 + Tauri v2\n(native window, no browser)"]
    end

    subgraph backend ["Backend (PyInstaller Executable)"]
        FastAPI["FastAPI REST API"]
        DB["SQLite Database"]
        Scheduler["APScheduler\n(scheduled price updates)"]
    end

    subgraph external ["External APIs (auto-updated)"]
        yfinance["yfinance\n(stocks, dividends, FX rates)"]
        CoinGecko["CoinGecko API\n(crypto prices)"]
    end

    subgraph storage ["Storage Options"]
        Local["Local Disk\n(default)"]
        NAS["Synology NAS\n(network share or headless server)"]
    end

    TauriApp -->|"HTTP(S) REST API"| FastAPI
    FastAPI --> DB
    FastAPI --> Scheduler
    Scheduler --> yfinance
    Scheduler --> CoinGecko
    DB --> Local
    DB --> NAS
```

---

## Tech Stack

### Backend

- **Python 3.14**
- **FastAPI** — async REST API, lightweight, auto-generates OpenAPI spec
- **Pydantic v2** — data validation and serialisation (used by FastAPI for all request/response models)
- **SQLAlchemy 2.0 + SQLite** — zero-config embedded database, single `.db` file; WAL mode enabled for concurrent read/write safety
- **Alembic** — database schema migrations
- **yfinance** — stocks, dividends, currency exchange rates (no API key needed); last known price retained if unavailable
- **httpx** — async HTTP client for CoinGecko and any other external REST calls (replaces synchronous `requests` to avoid blocking FastAPI's event loop)
- **python-jose** — JWT token generation and validation for authenticated network mode
- **ofxparse** — parsing OFX/QFX files for transaction import
- **structlog** — structured logging with configurable log levels; logs written to the app config directory with daily rotation and a 30-day retention limit
- **APScheduler** — background scheduled price/data refreshes
- **PyInstaller** — bundles backend into a single `.exe` / binary
- **pip-tools** — dependency management: `requirements.in` lists direct dependencies; `requirements.txt` is auto-generated with pinned transitive versions

### Frontend

- **Vue 3 + Vite + TypeScript**
- **Tauri v2** — wraps Vue into a native installable app for all platforms (own window, not a browser)
- **Tailwind CSS + shadcn-vue** — modern, accessible UI components with built-in dark mode support
- **ECharts** via vue-echarts — financial charts (portfolio value, budget vs actual, candlesticks)
- **TanStack Query for Vue** — data fetching and caching
- **Vue Router** — SPA navigation
- **Pinia** — state management
- **vee-validate + zod** — form validation with clear, user-friendly error messages

**UI/UX requirements:**
- **Dark mode**: full dark/light theme toggle, respecting the OS default on first launch
- **Responsive layout**: all views adapt from a large desktop monitor down to a mobile phone screen using Tailwind's responsive utilities
- **WebView-safe shell height**: `#app` is a flex column with `min-height: 0`; `App.vue` uses a plain **`<RouterView />`** (no root `<component :is>` wrapper). **`AppLayout`** / **`WizardPage`** roots carry **`flex-1 min-h-0 min-w-0`** as needed; `AppLayout` stays **`flex-row`** (sidebar \| main). Nested routes render under **`AppLayout`** with **`<component :is="Component" :key="route.fullPath">`** so each navigation remounts the page and avoids stale instances. `AppLayout` keeps `min-h-0` on `<main>` and the scroll wrapper for nested `overflow-y-auto`.
- **Accessibility**: keyboard navigation and screen reader support via shadcn-vue's ARIA-compliant components
- **Confirmation dialogs**: all destructive actions (delete transaction, remove account, clear portfolio) require explicit user confirmation before executing

### Packaging

| Artefact | Technology | Output |
|---|---|---|
| Backend | PyInstaller `--onefile` | Single `.exe` (Windows) / binary (macOS, Linux) |
| Frontend desktop | Tauri v2 build | `.exe` / `.msi` (Windows), `.dmg` (macOS), `.AppImage` (Linux) |
| Frontend Android | Tauri v2 build | `.apk` (sideload) or Google Play |
| Frontend iOS | Tauri v2 build | `.ipa` via App Store (requires Apple Developer account) |

Tauri is a **build-time only** dependency (Rust toolchain). The installed app uses the OS's built-in WebView — no Rust runtime, install size ~3–10 MB.

---

## Key Design Decisions

### Separate Backend and Frontend

- The backend binary runs independently and exposes the REST API on a configurable port
- Any Tauri frontend connects to a backend by URL (`http://localhost:8000` for local-only mode, `https://192.168.1.100:8000` for network/NAS mode)
- Multiple frontend variants can exist (full-featured, mobile-optimised, read-only) all targeting the same backend
- The OpenAPI spec (`openapi.json`, auto-generated by FastAPI) is the shared contract between them
- During development: backend runs via `uvicorn`, frontend runs via `npm run tauri dev` with a Vite proxy

### First-Run Wizard

On first launch the app presents a setup wizard before anything else:

1. **Language and locale** — sets date format, number format, and decimal separator
2. **Base currency** — the reporting currency for all summary views (e.g. EUR, USD)
3. **Data directory** — where the SQLite database will be stored (default: `~/rMoney/`); a file picker is shown so the user can point it at a NAS-mounted folder
4. **Network mode** (optional) — enable/disable remote access, set a password
5. **Summary** — shows a confirmation of all choices before writing anything

The wizard can be re-run at any time from Settings.

### Local + NAS Storage

- On first launch the first-run wizard guides the user to choose a data directory (defaults to `~/rMoney/`)
- If set to a Synology NAS-mounted network share, the `.db` file lives there — automatic sync across all devices with access to the same share
- The NAS can also run the backend as a headless server (Synology supports Python), making the app accessible from any device on the network at all times

### Security

- API is bound to `127.0.0.1` only (localhost) by default — not exposed to the network
- Optional network mode (required for NAS/mobile access):
  - Requires a user-configured password
  - JWT tokens issued on login; all API endpoints require a valid token in network mode
  - **TLS decision (v1.0):** Plain HTTP on the local LAN. Self-signed certificates require OS trust store configuration that differs per platform and per OS version, making automated setup unreliable. For a personal home-network app the threat model is casual snooping; a short-lived JWT over plain HTTP on a trusted LAN is an acceptable trade-off. HTTPS support can be added post-v1.0 once a clean cert-provisioning story is settled (e.g. a local CA or Let's Encrypt via a reverse proxy)
- JWT secret and password hash stored in `config.toml` (user config dir, OS-protected). `password_hash` excluded from all log output via `repr=False` on the dataclass field
- CORS restricted to known frontend origins only

### Dashboard (Home Screen)

The home screen is the first view after launch and provides an at-a-glance financial summary:

- **Net worth** — total assets minus liabilities, in base currency, with a trend spark line
- **Recent transactions** — last 5–10 transactions with quick-add button
- **Envelopes (plan vs actual)** — dashboard **Envelopes** card shows **used** (period expenses) and **rolled balance** (subtree) for the **user planning period** (`planning_period_start` / `planning_period_end` from `GET /dashboard/`), plan-through date, a **colored dot** next to each rolled balance driven by **`percent_used`**: period **spent** ÷ (**opening envelope balance at period start** + **deposits in the period** — income credited to the envelope plus **envelope transfers in**), as returned by `GET /dashboard/` (`usage_basis` + `percent_used`; configurable dot bands in Settings; defaults: **≤80% emerald**, **(80%, 100%] orange**, **catch-all red** when over that basis or when there was spend but **usage_basis** is zero, **red dot** when rolled balance is negative), optional **remaining per day** (balance ÷ days left including today), tree **collapse**, and **totals** for visible rows; envelope labels follow the hierarchy (short segment + indent in the widget; full path elsewhere). Every stored **income**/**expense** transaction is tied to an envelope: if the user leaves envelope unset, the API assigns a **built-in** root envelope — **Undistributed income** (income) or **General expenses** (expense) — so reporting and budgets always bucket spending consistently. **Envelope transfers** (`envelope_transfer`) reallocate balance between envelopes without changing bank account totals; **available** balance per envelope is exposed on `GET /envelopes/` for display (may be **negative**; transfers are not blocked by insufficient envelope balance)
- **Portfolio summary** — total portfolio value and day change in base currency
- **Upcoming** — recurring transactions due soon and upcoming dividend pay dates
- **Price update status** — timestamp of last successful price refresh; stale indicator if overdue

### Investment Data Model

- Hierarchical portfolios via a self-referencing `portfolios` table (enables sub-portfolios)
- Many-to-many: one investment can belong to multiple portfolios via a join table
- Each investment transaction records which portfolios it is reported in
- Investment transactions include `fees` and `fees_currency` — required for accurate cost basis and return calculations

### Multi-Currency Reporting

- The user configures a `base_currency` (e.g. EUR) in app settings
- All summary views (net worth, portfolio value, budget totals) convert amounts to `base_currency` using stored FX rates from the most recent scheduler run
- Original transaction/asset currencies are always preserved — conversion is display-only

### Resilience

- **Backend unavailable**: the frontend shows a persistent "Backend offline" banner and displays the last successfully loaded data in read-only mode; all write actions are disabled with a clear explanation
- **External API unavailable**: the scheduler retains the last known price and marks it as stale with a timestamp; the UI shows a "price as of X" indicator next to stale values
- **SQLite WAL mode**: enabled on all database connections to prevent write contention between the scheduler (background writes) and user actions (foreground writes)

### Operational Configuration

The backend requires a config file to bootstrap itself before the database is opened — it needs to know where the database lives and what port to listen on. This is separate from the user preferences stored in the `settings` database table.

- Config file: `config.toml` stored in the app config directory (`%APPDATA%\rMoney\` on Windows)
- Contents: data directory path, listening port, network mode on/off, encrypted JWT secret
- Created automatically by the first-run wizard; editable from the Settings page
- Never committed to git (lives outside the project folder entirely)

### Database Backup

- The backend performs an automatic daily backup of the SQLite `.db` file by copying it to a `backups/` subfolder in the user data directory, named with a timestamp (e.g. `rMoney_2026-03-17.db`)
- The last 30 daily backups are retained; older ones are automatically pruned
- Backup runs as an APScheduler job alongside price updates
- The user can also trigger a manual backup from the Settings page

### Data Export

- The backend exposes export endpoints for transactions and portfolio history
- Supported formats: **CSV** and **JSON**
- The frontend Settings page provides export buttons; downloaded files go to the user's standard Downloads folder

### Data Import

**Income/expense transactions**

- Supported formats:
  - **CSV** — generic, for files exported from banks or spreadsheets
  - **JSON** — for importing a previous rMoney export (full round-trip)
  - **OFX / QFX** — standard banking export format supported by most banks
- **Column mapping**: on CSV import the frontend presents a mapping step — the user matches columns from the file (e.g. "Date", "Amount", "Description") to rMoney fields (date, amount, payee, category, account). The mapping is saved as a named profile (`import_profiles` table) for re-use with the same bank's export format
- **Duplicate detection**: imported records are checked against existing records by date + amount + payee combination; likely duplicates are flagged for the user to confirm or skip before committing
- **Validation**: rows with missing required fields or unparseable values are listed in an import summary report; the user may fix and retry or skip invalid rows
- **Dry run**: the import always runs in preview mode first, showing a summary of what will be added, flagged, or skipped — the user confirms before data is written
- **Default envelopes**: on confirmed import, any transaction row with no `envelope_id` is stored against the same **built-in** envelope as API-created transactions (**Undistributed income** / **General expenses** by type), matching `POST /transactions/` behaviour

**Investment transactions (brokerage trade history)**

- Supported formats: **CSV** from any brokerage (column mapping with saved profiles applies here too)
- Imports buy/sell/dividend records into `investment_transactions`
- The user selects which portfolio(s) each batch of imported trades should be reported in during the import wizard
- Same duplicate detection and dry-run preview apply

---

## Project Structure

```
rMoney/
├── .git/
├── .gitignore
├── backend/                        # Self-contained Python package
│   ├── .venv/                      # Python virtual environment (git-ignored)
│   ├── main.py                     # FastAPI app entry point + PyInstaller launch logic
│   ├── database.py                 # SQLAlchemy engine/session (WAL mode enabled)
│   ├── models/                     # SQLAlchemy ORM models
│   ├── routers/                    # FastAPI route modules (finance, investments, portfolios, export)
│   ├── services/                   # Business logic (market data, backup, export, sync, envelope hierarchy, default system envelopes)
│   ├── scheduler.py                # APScheduler jobs (prices, backup)
│   ├── requirements.in             # Direct dependencies only (source of truth)
│   ├── requirements.txt            # Auto-generated pinned dependencies (via pip-tools)
│   ├── tests/                      # pytest test suite
│   └── openapi.json                # Auto-generated API contract (shared with frontends)
│
├── frontends/
│   ├── app-full/                   # Full-featured Vue 3 + Tauri v2 app (desktop + mobile)
│   │   ├── src/                    # Vue 3 source
│   │   │   ├── pages/              # Finance, Investments, Portfolios, Budget, Settings
│   │   │   └── components/
│   │   ├── src-tauri/              # Tauri shell (config, icons, permissions)
│   │   │   └── tauri.conf.json
│   │   ├── tests/                  # Vitest unit tests + Playwright E2E tests
│   │   └── package.json
│   │
│   └── app-mobile/                 # (Future) Lightweight mobile-first Vue 3 + Tauri v2 app
│       ├── src/
│       ├── src-tauri/
│       └── package.json
│
├── packaging/
│   └── backend.spec                # PyInstaller spec for backend standalone binary
│
└── docs/
    ├── project goal.md
    └── architecture.md             # This file
```

---

## Core Data Models

| Table | Description |
|---|---|
| `settings` | Singleton table for user preferences: base_currency, locale, date format, theme, **`planning_period_start_day`** (1–31, default 1): first day of each **planning period** for budget vs actual; day is clamped in shorter months (e.g. 31 → 28/29 Feb). **`envelope_usage_dot_rules_json`**: JSON for dashboard envelope **usage dots** (ordered `max_percent` bands + catch-all, `negative_balance_color`); validated by `schemas/envelope_usage_dot.py`; defaults as above |
| `accounts` | Cash, bank accounts, wallets — name, type, currency |
| `payees` | Payee directory — enables autocomplete on transaction entry and payee-level reporting |
| `transactions` | Cash-flow records: amount, currency, **type** (`income` / `expense` / `transfer` / **`envelope_transfer`**), date, **`account_id`** (nullable for **`envelope_transfer`** only — envelope moves are not tied to an account; required for other types), category (not used for transfers / envelope transfers), **envelope_id** (destination envelope; nullable in DB for legacy / `ON DELETE SET NULL`; **new income/expense writes and import** assign a default system envelope when null — see `envelopes`), optional **`source_envelope_id`** (source envelope when type is `envelope_transfer` only), payee_id, notes, recurrence_id, **counterparty_account_id** (account transfers only) |
| `recurrences` | Recurring transaction templates: frequency (daily/weekly/monthly/yearly), next_due_date, end_date |
| `categories` | Income/expense **trees** (`parent_id` self-FK, `ON DELETE RESTRICT`): **unique (name, type) among roots** and **unique name among siblings** under the same parent; subcategory **type** matches its parent. `display_path` in API (e.g. `Car › Gas`) for lists and dashboard, same idea as envelopes. On **first start** when the table is **empty**, the app seeds an **example** tree (Car/Household/Miscellaneous, Employment/Rental/Other, plus subcategories per product spec); rows are ordinary categories — editable/deletable like any other |
| `envelopes` | Budget envelopes — named groupings used to track spending against a plan. Optional **`parent_id`** (self-FK to `envelopes.id`, `ON DELETE RESTRICT` from child → parent) allows a tree; **`name` is unique per parent**. Optional **`system_role`** (`undistributed_income`, `general_expenses`) marks **built-in root** rows created at startup; they **cannot be deleted** and **cannot be nested under a parent**. REST includes **`display_path`** and **`system_role`** on output. **Delete:** `GET /envelopes/{id}/deletion-impact` returns `{ envelopes: [{ id, display_path }] }` (self + descendants, sorted by path). **`DELETE /envelopes/{id}?cascade_subenvelopes=true`** removes the whole subtree in **post-order** (leaves first). Without that flag, **`DELETE` returns 409** if any sub-envelopes exist. **`transactions.envelope_id`** and **`plans.envelope_id`** use **`ON DELETE SET NULL`** — deleting user envelopes clears those links but keeps rows (transactions may then show null until edited or backfilled) |
| `plans` | Budget plans — two modes: **recurring** (repeats automatically per period) and **one-off** (single specific period). Fields: category, envelope_id, plan_type, period_type, amount, start_date, end_date |
| `assets` | Stocks, crypto, fiat currency definitions: ticker, name, asset_type (stock/crypto/cash/other), exchange, currency |
| `asset_prices` | Historical price snapshots (auto-updated by scheduler); includes `is_stale` flag and `last_updated` timestamp |
| `dividend_events` | Ex-date, pay-date, dividend amount and currency |
| `portfolios` | Self-referencing table enabling sub-portfolios |
| `portfolio_memberships` | Asset ↔ portfolio many-to-many join |
| `investment_transactions` | Buy/sell/transfer records with portfolio assignments, fees, and fees_currency |
| `import_profiles` | Saved CSV column mapping profiles (name, source bank/broker, field mappings as JSON) |

---

## Logging

- The backend uses `structlog` for structured, consistent log output
- Log files are written to the app config directory (`%APPDATA%\rMoney\logs\` on Windows, etc.)
- Daily log rotation; last 30 days retained — older logs are automatically deleted
- Log level is configurable in Settings (default: `INFO`; `DEBUG` available for troubleshooting)
- Logs never contain sensitive data (passwords, JWT secrets, financial amounts are redacted)
- The user can open the log folder directly from the Settings page

---

## App Versioning

- The backend and each frontend carry independent semantic version numbers (`MAJOR.MINOR.PATCH`)
- The current version is displayed in the Settings page of the frontend
- Updates are manual: the user downloads a new installer from the project releases page
- On startup, the backend optionally checks a configurable URL for a newer version and shows a non-intrusive notification in the frontend if one is available (this check can be disabled in Settings)

---

## Uninstallation — Clean Removal Guarantee

Both the backend and frontend must leave **nothing behind** after uninstallation. This is enforced by design: files are only ever written to two well-known, cleanable locations.

### Two Storage Locations

| Location | What is stored | Who owns it |
|---|---|---|
| **User data directory** (user-chosen, e.g. `~/rMoney/`) | SQLite database, exported reports | User — asked before deletion |
| **App config directory** (OS-standard location) | Settings, cached prices, logs, connection config | App — always deleted on uninstall |

The app config directory follows OS conventions so the OS uninstaller can remove it automatically:

| Platform | App config path |
|---|---|
| Windows | `%APPDATA%\rMoney\` |
| macOS | `~/Library/Application Support/rMoney/` |
| Linux | `~/.config/rMoney/` |
| Android | App sandbox (managed by OS) |
| iOS | App sandbox (managed by OS) |

The SQLite database lives in the **user data directory** (separate from the above), which the user configures on first launch. This means even if the app config is wiped, the financial data is safe and can be reattached to a fresh install.

### Backend Uninstallation (PyInstaller `.exe`)

- The `.exe` is a single file — deleting it removes the app binary
- PyInstaller extracts a temporary folder at runtime (`%TEMP%\_MEIxxxxxx` on Windows). This is automatically deleted when the app exits cleanly. If the app crashes, the backend cleans up stale temp folders on next launch
- The app config directory (`%APPDATA%\rMoney\`) must be deleted as part of uninstall
- A companion **uninstall script** (`uninstall.bat` / `uninstall.sh`) is distributed alongside the backend binary. It:
  1. Stops the running backend process if active
  2. Deletes the app config directory
  3. Asks the user whether to also delete the user data directory (SQLite database)
  4. Deletes the `.exe` itself

### Frontend Uninstallation (Tauri)

- Tauri generates a proper native uninstaller for each platform:
  - **Windows**: WiX uninstaller, accessible from Add/Remove Programs — configured to also remove `%APPDATA%\rMoney\`
  - **macOS**: drag the `.app` to Trash; a companion uninstall script removes `~/Library/Application Support/rMoney/`
  - **Linux**: package manager handles removal (`.deb`, `.rpm`); `.AppImage` is a single file — delete it and remove `~/.config/rMoney/` manually or via script
  - **Android**: standard app uninstall from Settings removes all app sandbox data automatically — nothing remains
  - **iOS**: standard app delete from home screen removes all app sandbox data automatically — nothing remains

### Principles

- **No registry pollution**: The backend `.exe` never writes to the Windows registry. The Tauri frontend uses only the standard Tauri WiX registry entries which its own uninstaller removes
- **No global Python packages**: The venv is self-contained in the backend `.venv/` folder; PyInstaller bundles everything into the binary — no packages are installed system-wide
- **No Rust runtime**: Tauri uses the OS WebView — no Rust libraries are installed on the user's machine
- **User data is never silently deleted**: The SQLite database (user's financial records) is always preserved unless the user explicitly confirms deletion during uninstall

---

## Python Virtual Environment

A dedicated virtual environment **must always be used** for the backend. No Python packages are ever installed into the global Python installation.

### Location

The virtual environment lives inside the `backend/` folder:

```
rMoney/
├── backend/
│   ├── .venv/          # Virtual environment (excluded from git)
│   └── requirements.txt
```

### Setup (first time)

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1      # Windows PowerShell
# or
.venv/bin/activate               # macOS / Linux
pip install pip-tools
pip-sync requirements.txt
```

### Rules

- The `.venv/` folder is listed in `.gitignore` — it is never committed
- All `pip install` commands must be run with the venv active
- Direct dependencies are declared in `requirements.in`; never edit `requirements.txt` by hand
- After adding a new direct dependency to `requirements.in`, regenerate the pinned file:
  ```powershell
  pip-compile requirements.in   # regenerates requirements.txt
  pip-sync requirements.txt     # syncs .venv to match exactly
  ```
- Any terminal session working on the backend must activate the venv first — no exceptions
- CI/CD and packaging scripts (PyInstaller) always create and activate a fresh venv before building

### Verification

To confirm the venv is active, the terminal prompt will show `(.venv)` as a prefix, and `where python` (Windows) or `which python` (macOS/Linux) must point to a path inside `backend/.venv/`.

---

## Version Control (Git)

The project uses Git from day one. The repository root is `rMoney/` (local checkout folder name may differ).

**GitHub:** `https://github.com/Aitzgorri/rMoney_cursor` (repository name **`rMoney_cursor`**; GitHub redirects from the old name if it was renamed).

### Repository Structure

```
rMoney/
├── .git/
├── .gitignore
└── ...
```

### .gitignore Coverage

- **Python**: `__pycache__/`, `*.pyc`, `*.pyo`, `venv/`, `.venv/`, `dist/`, `build/`, `*.egg-info/`, `.env`
- **Node / Vue**: `node_modules/`, `frontends/*/dist/`
- **Tauri / Rust**: `frontends/*/src-tauri/target/`
- **PyInstaller**: `packaging/dist/`, `packaging/build/`, `*.exe` binaries (the `.spec` file itself is committed)
- **IDE**: `.vscode/`, `.cursor/`, `.idea/`
- **Sensitive**: `.env`, `*.key`, `secrets.*`

### Branching Strategy

| Branch | Purpose |
|---|---|
| `main` | Stable, releasable code only |
| `develop` | Integration branch — all features merge here first |
| `feature/<name>` | Individual features (e.g. `feature/investment-portfolios`) |
| `fix/<name>` | Bug fixes |
| `release/<version>` | Release preparation (version bumps, final testing) |

### Commit Convention

Commits follow the [Conventional Commits](https://www.conventionalcommits.org/) format:

```
<type>(<scope>): <short description>

feat(backend): add dividend event model
fix(frontend): correct portfolio balance calculation
chore(deps): update yfinance to 0.2.x
docs: update architecture with git workflow
```

Types: `feat`, `fix`, `refactor`, `test`, `docs`, `chore`, `style`

---

## External Data Sources

| Data | Primary source | Fallback | Cost |
|---|---|---|---|
| Stock prices, dividends, FX rates | `yfinance` (Yahoo Finance) | Last known price retained; UI shows stale indicator | Free, no API key |
| Crypto prices | CoinGecko REST API (free tier) | Last known price retained; UI shows stale indicator | Free, no key required |
| Updates | APScheduler — configurable interval (default: every 15 min during market hours) | — | — |

**Reliability note**: `yfinance` is a reverse-engineered scraper and can break without notice when Yahoo changes its API. The scheduler catches all fetch exceptions, logs them, and continues with stale data rather than crashing. If `yfinance` becomes unreliable long-term, the services layer is designed to swap in an alternative source (e.g. Alpha Vantage free tier) with minimal change.
