# User stories

This file holds **named user stories** with a short **description** each, plus **implementation details** where work is already done. Phase-level summaries stay in [`implementation.md`](implementation.md); this document is the place for full behaviour notes and file-level pointers.

For each implemented story, **Branch**, **Commit** (short SHA), and **Committed** (commit date, ISO `YYYY-MM-DD` from `git`) record where the work was integrated. Update these when you land follow-up fixes or merge via another branch.

---

## Table of contents

### Phase 15 — Enhancements

| # | Story | Status | Branch | Commit | Committed |
|---|--------|--------|--------|--------|-----------|
| 1 | [Hierarchical envelopes](#phase-15-1-hierarchical-envelopes) | ✅ Implemented | `feature/phase-15-envelope-ui` | `1b3aa57` | 2026-03-22 |
| 2 | [Default envelopes](#phase-15-2-default-envelopes) | ✅ Implemented | `feature/phase-15-envelope-ui` | `39e2a08` | 2026-03-22 |
| 3 | [Category vs envelope column labels](#phase-15-3-category-vs-envelope-column-labels) | ✅ Implemented | `feature/phase-15-envelope-ui` | `8ec1f7e` | 2026-03-25 |
| 4 | [Account transfers](#phase-15-4-account-transfers) | ✅ Implemented | `feature/phase-15-envelope-ui` | `8a123ae` | 2026-03-25 |
| 5 | [Dashboard transaction modal parity with Finance](#phase-15-5-dashboard-transaction-modal-parity-with-finance) | ✅ Implemented | `feature/phase-15-envelope-ui` | `b5752d1` | 2026-03-26 |
| 6 | [Same category names for income and expense](#phase-15-6-same-category-names-for-income-and-expense) | ✅ Implemented | `feature/phase-15-envelope-ui` | `8fb52d7` | 2026-03-26 |
| 7 | [Category indentation](#phase-15-7-category-indentation) | ✅ Implemented | `feature/phase-15-envelope-ui` | `c7a054e` | 2026-03-26 |
| 8 | [Income and expense categories settings column separation](#phase-15-8-income-and-expense-categories-settings-column-separation) | ✅ Implemented | `feature/phase-15-envelope-ui` | `1520819` | 2026-03-26 |
| 9 | [Add default categories](#phase-15-9-add-default-categories) | ✅ Implemented | `feature/phase-15-envelope-ui` | `a95813d` | 2026-03-26 |
| 10 | [Envelope crediting](#phase-15-10-envelope-crediting) | ✅ Implemented | `feature/phase-15-envelope-ui` | — | — |
| 11 | [Planning time period](#phase-15-11-planning-time-period) | ✅ Implemented | `feature/phase-15-envelope-ui` | — | — |
| 12 | [Dashboard page update](#phase-15-12-dashboard-page-update) | ✅ Implemented | `feature/phase-15-envelope-ui` | — | — |
| 13 | [Budgeting](#phase-15-13-budgeting) | ✅ Implemented | — | — | — |

---

## Phase 15 — Enhancements

### Phase 15 — 1. Hierarchical envelopes

**Name:** Hierarchical envelopes

**Description:** Users can organise envelopes in a tree (optional parent per envelope), delete safely with clear impact, and see consistent display paths everywhere (API, Finance, Dashboard). Subtree delete is explicit and confirmed; leaves delete with a simple confirm.

**Status:** ✅ Implemented

**Branch:** `feature/phase-15-envelope-ui`
**Commit:** `1b3aa57`
**Committed:** 2026-03-22

**Implementation details**

**Behaviour**

- Each envelope may have an optional **parent** (`parent_id` → `envelopes.id`). Names are unique **per parent** (roots: unique among top-level; children: unique among siblings).
- **Deleting a parent removes its whole subtree** (all descendant envelopes). The UI must **confirm** after showing which envelopes will be deleted (`display_path` list). Leaf envelopes delete with a simple confirm.
- API `GET/POST/PATCH /envelopes` responses include `parent_id` and computed **`display_path`**. List order is by `display_path` (case-insensitive). PATCH accepts `parent_id: null` to move an envelope to the top level.
- **`GET /envelopes/{id}/deletion-impact`** — returns `{ envelopes: [{ id, display_path }] }` for the envelope and every descendant (sorted by path) so the client can build the confirmation message.
- **`DELETE /envelopes/{id}`** — allowed for a **leaf** only. If the envelope has sub-envelopes, returns **409** unless **`?cascade_subenvelopes=true`**, in which case the backend deletes the subtree in leaf-first order (FK-safe). Transactions/plans keep amounts; `envelope_id` is cleared per existing FK rules.
- Dashboard `envelope_name` fields use the same display path for recent transactions and budget rows (including built-in default envelope names).
- **Default routing (related Phase 15 story 2):** `POST`/`PATCH` `/transactions/` and confirmed **import** assign **Undistributed income** or **General expenses** when `envelope_id` is omitted or null, by transaction type.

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
- `EnvelopeFormModal.vue`, `TransactionFormModal.vue`, `PlanFormModal.vue` — envelope/parent `<select>`s use **`flattenEnvelopesTree`** + **`indentedEnvelopeOptionLabel`** (NBSP indent); **`BudgetPage.vue`** worksheet (envelope selects) and **vs Actual** envelope table use tree order + indent.
- **App shell (height chain):** `style.css` — `#app` flex column + `min-height: 0`; `App.vue` — flex wrapper + plain **`RouterView`** (no top-level `<component :is>`); `AppLayout.vue` — **`flex-1 min-w-0 flex-row`**, `min-h-0` on `<main>`, scroll wrapper + nested **`RouterView` v-slot** with **`:key="route.fullPath"`** on the inner `<component :is>` so routes remount after tab switches; **`WizardPage`** — `flex-1 min-w-0 min-h-screen` on the root.
- `DashboardPage.vue` — safe budget `percent_used`, header/contrast; main content keyed off **cached `data`** when present (TanStack Query v5: avoid gating only on `isLoading` during background refetch); loads **`/envelopes/`** so the budget widget matches Finance tree order/indent.
- E2E: `tests/e2e/fixtures/api-mocks.ts` — `MOCK_ENVELOPES` includes built-in rows with `system_role`; `GET …/deletion-impact` returns `{ envelopes: [...] }`.
- Tests: `backend/tests/test_envelopes.py` — hierarchy + system-envelope rules; `backend/tests/test_transactions.py` / `test_dashboard.py` — default envelope assignment; `backend/tests/conftest.py` — seeds system envelopes per test client session.

---

### Phase 15 — 2. Default envelopes

**Name:** Default envelopes

**Description:** Every income/expense transaction gets a sensible default envelope when none is chosen: built-in **Undistributed income** and **General expenses** system roots, seeded at startup, enforced in API and import, with safe rules for editing or deleting those system rows.

**Status:** ✅ Implemented

**Branch:** `feature/phase-15-envelope-ui`
**Commit:** `39e2a08`
**Committed:** 2026-03-22

**Implementation details**

- Two **system** root envelopes (`system_role` on `envelopes`): **Undistributed income** (`undistributed_income`) and **General expenses** (`general_expenses`). Created on app startup (after migrations) via `services/default_envelopes.py`; pytest seeds the same rows in the test client fixture.
- **POST/PATCH** `/transactions/`: if `envelope_id` is omitted or null, it is set to the matching system envelope by transaction **type** (income → undistributed, expense → general). Import confirm path uses the same rule.
- **Startup backfill**: existing rows with `envelope_id IS NULL` are updated to the appropriate default.
- **DELETE** a system envelope → **409**; **PATCH** `parent_id` to non-null on a system envelope → **400** (must stay top-level). Names may still be patched.
- **Frontend**: `EnvelopeOut.system_role`; Finance Envelopes list shows **Built-in** instead of delete for system rows.

*(See also backend/frontend bullets under story 1 where `default_envelopes` and system envelopes are integrated.)*

---

### Phase 15 — 3. Category vs envelope column labels

**Name:** Category vs envelope column labels

**Description:** Columns named **Category** must show only the transaction category, never the envelope as a fallback. **Envelope** is its own column wherever the UI shows both concepts.

**Status:** ✅ Implemented

**Branch:** `feature/phase-15-envelope-ui`
**Commit:** `8ec1f7e`
**Committed:** 2026-03-25

**Implementation details**

- **`FinancePage.vue`** (transactions tab): replaced combined category/envelope cell with **`transactionCategoryLabel`** + **`transactionEnvelopeLabel`**; added **Envelope** column (`lg+`).
- **`DashboardPage.vue`** (recent transactions table): **Category** uses `category_name` only; **Envelope** uses `envelope_name` (API display path). Column breakpoints and **column order** are user-configurable (Settings → General); default order: Date, Envelope, Category, Notes, Account, Amount; visibility defaults: Category from `lg`, Envelope from `md`.

---

### Phase 15 — 4. Account transfers

**Name:** Account transfers

**Description:** Users can record a **transfer** between two accounts (same currency), alongside income and expense. Balances and lists reflect money leaving one account and arriving at the other; transfers do not use budget envelopes.

**Status:** ✅ Implemented

**Branch:** `feature/phase-15-envelope-ui`
**Commit:** `8a123ae`
**Committed:** 2026-03-25

**Implementation details**

- `TransactionType.transfer` with `counterparty_account_id` (same currency as both accounts). One row: money leaves `account_id`, arrives at counterparty. Balances and list/export treat transfers on both sides; envelopes stay unset.
- UI: **Transfer** next to Income/Expense in `TransactionFormModal.vue` and `QuickAddModal.vue`; Finance table and dashboard recent tx show **From → To** and **↔** amount styling.
- Migration: `backend/alembic/versions/c3d4e5f6a7b8_transfer_counterparty_account.py`; tests in `backend/tests/test_transactions.py`, `test_dashboard.py`.

---

### Phase 15 — 5. Dashboard transaction modal parity with Finance

**Name:** Dashboard transaction modal parity with Finance

**Description:** The flow on the Dashboard to add or edit a transaction should expose the **same fields and behaviour** as the full transaction modal on the Finance page (categories, envelopes, payee, recurrence, transfer, etc.), not a reduced “quick add” only.

**Status:** ✅ Implemented

**Branch:** `feature/phase-15-envelope-ui`
**Commit:** `b5752d1`
**Committed:** 2026-03-26

**Implementation details**

- `DashboardPage.vue` uses shared **`TransactionFormModal.vue`** with the same queries as Finance: `/accounts/`, `/categories/`, `/envelopes/`, `/payees/`, `/recurrences/`.
- **Add Transaction** header CTA and empty-state CTA open the modal for a new transaction; **Edit** (pencil) on each recent row loads **`GET /transactions/{id}`** then opens the modal (parity with Finance edit).
- `TransactionFormModal.vue`: **Escape** closes the dialog (keyboard parity with the old quick-add panel).
- Removed **`QuickAddModal.vue`** (dashboard-only); E2E mocks return full `TransactionOut` for `GET /transactions/{id}`; `MOCK_ACCOUNTS` matches `AccountOut` (`account_type`, no stray `type` field).

---

### Phase 15 — 6. Same category names for income and expense

**Name:** Same category names for income and expense

**Description:** As user I want to be able to set up categories with the same name for expense category and income category. Within income categories and expense categories there must not be categories with the same name

**Status:** ✅ Implemented

**Branch:** `feature/phase-15-envelope-ui`
**Commit:** `8fb52d7`
**Committed:** 2026-03-26

**Implementation details**

- **ORM:** `Category` uses `UniqueConstraint("name", "type", name="uq_categories_name_type")` instead of a global unique `name` (`models/finance.py`).
- **Migration:** `alembic/versions/2eb6678bcc4b_category_name_unique_per_type.py` rebuilds `categories` on SQLite (`PRAGMA foreign_keys=OFF`, copy rows, drop/rename) because the old `UNIQUE (name)` had no stable Alembic batch name.
- **API:** `POST`/`PATCH` `/categories/` still return **409** on `IntegrityError`, with detail *“A category with that name already exists for this type”*.
- **Tests:** `test_same_category_name_income_and_expense_allowed`, `test_duplicate_category_same_type_returns_409` (`tests/test_categories.py`).
- **UI:** `PlanFormModal` category `<option>` labels append `(income)` / `(expense)` when names collide; Finance category rows already distinguish type via the colored dot.

---

### Phase 15 — 7. Category indentation

**Name:** Category indentation

**Description:** As user I want to be able to set up sub-categories and see them with indentation in lists and reports, in the same way as in case of the envelopes.

**Status:** ✅ Implemented

**Branch:** `feature/phase-15-envelope-ui`
**Commit:** `c7a054e`
**Committed:** 2026-03-26

**Implementation details**

- **ORM:** `Category.parent_id` self-FK (`RESTRICT`); partial uniques `ix_categories_name_type_root` (root) and `ix_categories_parent_name` (siblings); migration `f8a9b0c1d2e3_category_parent_hierarchy.py`.
- **Service:** `services/category_hierarchy.py` — `category_display_path`, descendants, subtree delete order, deletion impact, parent assignment (no cycles; parent must match child **type**).
- **API:** `CategoryOut` includes `parent_id`, `display_path`; `POST`/`PATCH` validate parent; `GET /categories/{id}/deletion-impact`; `DELETE` with `cascade_subcategories=true` when children exist (mirror envelopes).
- **Dashboard:** recent-transaction `category_name` uses full **display path** (reports).
- **Frontend:** `utils/categories.ts` (tree flatten, parent picker, labels); Finance **Categories** tab — expense/income sections with envelope-style indent; `CategoryFormModal` parent `<select>`; `TransactionFormModal` / `PlanFormModal` use indented options / `categoryLabel`.

---

# Phase 15 — 8. Income and expense categories settings column separation

**Name:** Income and expense categories settings column separation

**Description:** As user I want to see in the Finance page the income and expense categories separated in two separate columns.

**Status:** ✅ Implemented

**Branch:** `feature/phase-15-envelope-ui`
**Commit:** `1520819`
**Committed:** 2026-03-26

**Implementation details**

- **Finance → Categories:** Expense and income are **side-by-side** from `md` breakpoint up (`grid grid-cols-1 md:grid-cols-2`); each type is its own card with header, tree rows, and edit/delete actions. Narrow screens stack columns. Regions use `aria-label` for assistive tech.
- Story title predates the description; behaviour lives on **Finance**, not Settings.

---

### Phase 15 — 9. Add default categories

**Name:** Add default categories

**Description:** As user I want to have with a fresh app installation default categories. These default categories shall be for expense: Car, Household and Miscellaneous. For income Employment, Rental and Other. Car shall have sub-categories Maintenance, Charging and Gasoline. Employment shall have sub-categories salary, bonus and Travel compensation. These categories shall not be different to any which the user will add. They serve as example for the user and may be edited or deleted as categories added by user.

**Status:** ✅ Implemented

**Branch:** `feature/phase-15-envelope-ui`
**Commit:** `a95813d`
**Committed:** 2026-03-26

**Implementation details**

- **`services/default_categories.py`:** `ensure_default_categories(session)` — if `Category` count is **0**, inserts **12** rows (expense: Car + Maintenance/Charging/Gasoline, Household, Miscellaneous; income: Employment + Salary/Bonus/Travel compensation, Rental, Other). No flags; same model as user-created categories.
- **`main.py`:** `_ensure_default_categories_db()` runs after `_ensure_default_envelopes_db()` in app lifespan; commits only when seeding occurred.
- **Tests:** `tests/test_default_categories.py` — tree shape, idempotency, parent/type links.

---

### Phase 15 — 10. Envelope crediting

**Name:** Envelope crediting

**Description:** As user I want to add money to envelopes and when withdrawing I want to see the balance of the envelope. The logic is that if I have for example in the envelope called Undistributed income some money I want to move it across envelopes. When withdrawing money I shall be able to specify from which envelope it shall be withdrawn.

**Status:** ✅ Implemented

**Branch:** `feature/phase-15-envelope-ui`
**Commit:** —
**Committed:** —

**Implementation details**

- **`TransactionType.envelope_transfer`** with **`source_envelope_id`** (from) and **`envelope_id`** (to); **`account_id`** is **NULL** on the row (envelope moves are not tied to a bank account). **Bank balances** are unchanged (only income/expense/transfer affect account totals).
- **`services/envelope_balance.py`:** per-envelope **available** = income to envelope + `envelope_transfer` in − expense from envelope − `envelope_transfer` out (may be negative); **`validate_envelope_transfer`** checks envelopes exist and source ≠ destination on POST/PATCH and JSON import confirm.
- **`GET /envelopes/`** (and single-envelope GET/POST/PATCH responses): **`available_balance`** on each **`EnvelopeOut`**.
- **`GET /transactions/?envelope_id=`** matches rows where the envelope is **destination or source** of an envelope transfer.
- **`RecentTransactionOut.source_envelope_name`** for dashboard recent list; **`account_name`** null for envelope transfers; envelope column shows **source → destination** for envelope transfers.
- **Frontend:** `TransactionFormModal` **Envelope** type has no account field; expense form shows **Available** under the envelope picker (from `available_balance`); Finance list + filter **Envelope**; dashboard recent styling (⇄, amber).
- **Alembic:** `g0a1b2c3d4e5_transaction_source_envelope.py` (**`source_envelope_id`**); `i0j1k2l3m4n5_envelope_transfer_null_account.py` (**`account_id`** nullable for envelope transfers).
- **Import/export:** CSV/JSON include **`source_envelope_id`**; duplicate detection for envelope transfers uses source + destination envelopes.

---

### Phase 15 — 11. Planning time period

**Name:** Planning time period

**Description:** As user I want to have the possibility to set my own planning and reporting time period. For example I shall be able to specify that my time period is from 15th of each month until the 14th of next month. If I would set the 30th of the month as the starting or ending day, in February it would be considered the 28th or 29th depending on the year. Default is from 1st of each month until the end of the same month.

**Status:** ✅ Implemented

**Branch:** `feature/phase-15-envelope-ui`
**Commit:** —
**Committed:** —

**Implementation details**

- **`settings.planning_period_start_day`** (1–31, default **1**): period runs from that **calendar day** (clamped to the month’s length) through the day **before** the next period’s start (e.g. **15** → 15th … 14th next month; **1** → full calendar month).
- **`services/planning_period.py`:** `planning_period_bounds(today, start_day)`; used by **`GET /dashboard/`** for plan overlap and envelope **spent** sums.
- **`DashboardOut`:** `planning_period_start` / `planning_period_end` (ISO dates) replace legacy `month` string.
- **`GET/PATCH /settings/`:** `planning_period_start_day` on **`AppSettingOut`** / **`AppSettingUpdate`** (validation 1–31).
- **Frontend:** Settings → General → “Planning period starts on day”; saving invalidates **`dashboard`**; Dashboard header + Budget **vs Actual** show the inclusive range.
- **Alembic:** `h0b1c2d3e4f5_settings_planning_period_start_day.py`.

---

### Phase 15 — 12. Dashboard page update

**Name:** Dashboard page update

**Description:** As user I want to change the Dashboard page, as follows.
1. Remove accounts widgets.
2. Change the Budget widget to Envelope widget specifying until which plan date.
   2.1. For each envelope show used (withdrawn) money since start of planning time period, remaining money.
   2.2. Add a settings icon, which when clicked displays a modal with list of envelopes where it will be possible to select for each envelope whether it shall display the remaining money divided by the number of days until the end of the planning period including today.
   2.3. Enable collapsing and expanding the envelopes.
   2.4. At the bottom include also sum of used (withdrawn) money since start of planning time period and remaining money.

**Status:** ✅ Implemented

**Branch:** `feature/phase-15-envelope-ui`
**Commit:** —
**Committed:** —

**Implementation details**

- **Removed** account balance cards from the dashboard home view (accounts remain loaded for the transaction modal only).
- **Envelopes** card replaces the old “Budget” block: shows **plan through** `planning_period_end`, the inclusive planning range, and **days left** in the period (including today) for per-day remaining math.
- Each row: **Used** (`spent` in period), **rolled balance** (bold) with a **colored usage dot** from **`percent_used`** = period spent ÷ (**opening balance at period start** + **in-period deposits**: income to envelope + envelope transfers in); defaults: ≤80% **emerald**, (80%, 100%] **orange**, over that basis / spend with zero basis **red**, negative rolled balance **red**; configurable under Settings → General; optional **≈ amount / day** when enabled in settings.
- **Gear** opens **`DashboardEnvelopeSettingsModal`**: list of all envelopes (tree order + indent); per envelope, checkbox to show **remaining ÷ days left**; persisted in **`localStorage`** (`rmoney_dash_env_daily_v1`) via **`stores/dashboardEnvelopeWidget.ts`**.
- **Collapse / expand** parent rows (chevron when a descendant also has a budget row in the widget); collapsed ids in **`localStorage`** (`rmoney_dash_env_collapsed_v1`); visibility uses **`envelopeRowHiddenByCollapsedAncestor`** in **`utils/envelopes.ts`**.
- **Footer** **Total (visible)**: sum of **Used** and **Left** over visible rows only (respects collapse).
- **`GET/PATCH /settings/`:** **`envelope_usage_dot_rules`** (nested bands + `negative_balance_color`); Settings → General editor; DB column **`settings.envelope_usage_dot_rules_json`**; Alembic `j2k3l4m5n6o7_settings_envelope_usage_dot_rules.py`.

---

### Phase 15 — 13. Budgeting

**Name:** Budgeting

**Description:** As user I want to be able to create two types of budget: Envelope budget and Category budget
1. Create two separate pages for Envelope budget and Category budget (use the existing Budget page for one of these)
2. The budget shall be created as follows:
   1. Category budget
      1.1. I want to be able to set a plan for each category for either the plan time period or year
      1.2. I want to be able to see report based on the time period or annually
      1.3. This category budget is not linked to envelopes. It will compare real income or expenses with these planned income and expenses categories
   2. Envelope budget
      2.1. I want to be able to set a plan for regular transfers between envelopes. The default option for the "From" envelope shall be Undistributed income envelope.
      2.2. To set the transfers, I want a page where I will be able:
         2.2.1. to add various Income. To define an income I want to write name of the income, amount and envelope. the default envelope shall be Undistributed income.
            2.2.1.1. The amount shall be formatted in line with the Base currency set in Settings in the General tab. The currency shall not have own field.
         2.2.2. To add various Expenses. To define an expense I want to write parent expense, name of the expense, amount, frequency and envelope
            2.2.2.1. The amount shall be formatted in line with the Base currency set in Settings in the General tab. The currency shall not have own field.
         2.2.3. For expenses which have sub-expenses there can't be set any amounts, but their amounts are calculated as a sum from all the sub-expenses
         2.2.4. The frequency can be monthly, quarterly, yearly
            2.2.4.1. Default is monthly
            2.2.4.2. User inputs amount for one of these frequencies and the others are automatically calculated
      2.3. The sum of all income and expenses shall be automatically calculated
      2.4. Income and Expenses shall be in separate widgets. A separate widget shall be also for Envelopes showing how much will be transferred to them monthly / quarterly and yearly.
         2.4.1. They shall be in the form of table
      2.5. The difference between Income and Expenses shall be visible and automatically calculated
         2.5.1. If Income sum will be higher than Expenses it will mean expenses may be risen.
      2.6. This is basically a plan how to distribute the planned income among envelopes. Ideally the income amount shall be the same as expense amount.
   3. The new envelope worksheet and category plans replace today’s generic plans
   4. Incomes will create a regular income which will be added to the transactions on the specified day in defined frequency and from the date as defined.
      4.1. User will be able to add a new income by manually saving it
      4.2. User will be able to update an existing income
   5. Changing any expense shall automatically also calculate the Envelope amount, but shall not be automatically saved, the user has to manually save it.
   6. Saving, or updating, the expense will result into creation, or update, of a regular envelope transfer
      6.1. Transfers may not always use Undistributed income as the "From"
      6.2. User may select another in the confirmation modal when saving or updating the regular transfer, together with the since date.
   7. Category budget: “year” is calendar year (Jan–Dec)
   8. Expense hierarchy “parent” - new budget-only tree
   9. Transfers will be always monthly. The other frequencies are just a visual aid to planning.
   10. Envelopes only on leaf expenses


**Status:** ✅ Implemented

**Branch:** —
**Commit:** —
**Committed:** —

**Implementation details**

- **Backend:** `category_budget_entries`, `envelope_budget_incomes`, `envelope_budget_expenses`; `GET/POST/PATCH/DELETE /category-budget/entries`, `GET /category-budget/report`; `GET/PUT /envelope-budget/sheet`, publish endpoints for income and expense lines; dashboard **planned** from envelope worksheet leaf expenses (not generic `Plan`). See Alembic `k1l2m3n4o5p6_phase15_budgeting_tables.py` and routers `category_budget`, `envelope_budget`.
- **Frontend:** `/budget` — envelope worksheet + vs actual + publish modals; `/category-budget` — category budget entries + vs actual report (period / calendar year). Nav: **Budget**, **Cat. budget**. **Routing / WebView:** app shell uses `#app` + `App.vue` + `AppLayout` `flex` / `min-h-0` chain (see **Phase 15 — 1** frontend bullets) so main content stays visible after tab changes. **Data:** budget/category pages prefer showing UI when **cached query `data` exists** (not `isLoading` alone); envelope sheet watcher uses **`flush: 'sync'`** and a narrow **`onMounted` + `getQueryData`** fallback if `sheet` is unset on remount.

---

*When adding new stories, append a row to the **Table of contents** above (including **Branch**, **Commit**, **Committed** when known) and a new section using the same **Name / Description / Status / Branch / Commit / Committed / Implementation details** pattern.*
