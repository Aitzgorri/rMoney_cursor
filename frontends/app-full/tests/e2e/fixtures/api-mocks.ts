/**
 * Shared API mock fixtures for rMoney E2E tests.
 *
 * All tests intercept HTTP calls to http://127.0.0.1:8000 so they run
 * without a real backend.  The helper `mockApi` registers the most common
 * routes; individual tests can override specific routes as needed.
 */
import { type Page } from '@playwright/test'

// ---------------------------------------------------------------------------
// Mock payloads
// ---------------------------------------------------------------------------

export const MOCK_HEALTH = { status: 'ok', version: '1.0.1' }

export const MOCK_WIZARD_COMPLETE  = { completed: true }
export const MOCK_WIZARD_INCOMPLETE = { completed: false }

export const MOCK_SETTINGS = {
  locale: 'en-GB',
  base_currency: 'EUR',
  date_format: 'YYYY-MM-DD',
  theme: 'system',
  planning_period_start_day: 1,
}

export const MOCK_ACCOUNTS = [
  {
    id: 1,
    name: 'Checking',
    currency: 'EUR',
    account_type: 'bank',
    description: null,
    is_active: true,
  },
  {
    id: 2,
    name: 'Savings',
    currency: 'EUR',
    account_type: 'bank',
    description: null,
    is_active: true,
  },
]

export const MOCK_DASHBOARD = {
  as_of: '2025-03-21',
  planning_period_start: '2025-03-01',
  planning_period_end: '2025-03-31',
  accounts: [
    { id: 1, name: 'Checking', currency: 'EUR', account_type: 'bank', balance: '1500.00' },
    { id: 2, name: 'Savings',  currency: 'EUR', account_type: 'bank', balance: '8200.00' },
  ],
  recent_transactions: [
    {
      id: 1, date: '2025-03-15', amount: '45.00', currency: 'EUR',
      type: 'expense', account_name: 'Checking', notes: 'Groceries',
      category_name: 'Food', envelope_name: 'Food', source_envelope_name: null, payee_name: 'Supermarket',
    },
    {
      id: 2, date: '2025-03-14', amount: '2800.00', currency: 'EUR',
      type: 'income', account_name: 'Checking', notes: 'Salary',
      category_name: 'Salary', envelope_name: null, source_envelope_name: null, payee_name: 'Employer',
    },
  ],
  envelope_budgets: [
    { envelope_id: 1, envelope_name: 'Food', planned: '400.00', spent: '120.00', usage_basis: '400.00', percent_used: 30.0 },
    { envelope_id: 2, envelope_name: 'Transport', planned: '200.00', spent: '55.00', usage_basis: '200.00', percent_used: 27.5 },
  ],
  upcoming_recurrences: [
    {
      id: 1, frequency: 'monthly', next_due_date: '2025-04-01',
      days_until_due: 11, last_amount: '12.99', last_currency: 'EUR',
      last_notes: 'Netflix', account_name: 'Checking',
    },
  ],
}

export const MOCK_TRANSACTIONS = {
  items: [
    {
      id: 1, date: '2025-03-15', amount: '45.00', currency: 'EUR',
      type: 'expense', account_id: 1, account_name: 'Checking',
      notes: 'Groceries', payee_id: null, category_id: 1,
      envelope_id: 1, recurrence_id: null, counterparty_account_id: null,
    },
  ],
  total: 1,
  page: 1,
  page_size: 50,
}

/** Full `TransactionOut` for GET `/transactions/{id}` (Dashboard edit). */
export const MOCK_TRANSACTION_DETAIL_1 = {
  id: 1,
  account_id: 1,
  date: '2025-03-15',
  amount: '45.00',
  currency: 'EUR',
  type: 'expense',
  category_id: 1,
  envelope_id: 1,
  source_envelope_id: null,
  payee_id: null,
  notes: 'Groceries',
  recurrence_id: null,
  counterparty_account_id: null,
  created_at: '2025-01-01T00:00:00',
  updated_at: '2025-01-01T00:00:00',
}

export const MOCK_TRANSACTION_DETAIL_2 = {
  id: 2,
  account_id: 1,
  date: '2025-03-14',
  amount: '2800.00',
  currency: 'EUR',
  type: 'income',
  category_id: 2,
  envelope_id: null,
  source_envelope_id: null,
  payee_id: null,
  notes: 'Salary',
  recurrence_id: null,
  counterparty_account_id: null,
  created_at: '2025-01-01T00:00:00',
  updated_at: '2025-01-01T00:00:00',
}

export const MOCK_CATEGORIES = [
  {
    id: 1,
    name: 'Food',
    type: 'expense',
    parent_id: null,
    display_path: 'Food',
    created_at: '2025-01-01T00:00:00',
    updated_at: '2025-01-01T00:00:00',
  },
  {
    id: 2,
    name: 'Salary',
    type: 'income',
    parent_id: null,
    display_path: 'Salary',
    created_at: '2025-01-01T00:00:00',
    updated_at: '2025-01-01T00:00:00',
  },
]

export const MOCK_ENVELOPES = [
  {
    id: 1,
    name: 'Food',
    parent_id: null,
    display_path: 'Food',
    system_role: null,
    available_balance: '120.00',
    created_at: '2025-01-01T00:00:00',
    updated_at: '2025-01-01T00:00:00',
  },
  {
    id: 2,
    name: 'Transport',
    parent_id: null,
    display_path: 'Transport',
    system_role: null,
    available_balance: '80.00',
    created_at: '2025-01-01T00:00:00',
    updated_at: '2025-01-01T00:00:00',
  },
  {
    id: 101,
    name: 'Undistributed income',
    parent_id: null,
    display_path: 'Undistributed income',
    system_role: 'undistributed_income',
    available_balance: '500.00',
    created_at: '2025-01-01T00:00:00',
    updated_at: '2025-01-01T00:00:00',
  },
  {
    id: 102,
    name: 'General expenses',
    parent_id: null,
    display_path: 'General expenses',
    system_role: 'general_expenses',
    available_balance: '200.00',
    created_at: '2025-01-01T00:00:00',
    updated_at: '2025-01-01T00:00:00',
  },
]

export const MOCK_RECURRENCES: unknown[] = []

export const MOCK_BACKEND_INFO = {
  version: '1.0.1',
  db_path: 'C:\\Users\\user\\AppData\\Roaming\\rMoney\\rmoney.db',
  backup_dir: 'C:\\Users\\user\\AppData\\Roaming\\rMoney\\backups',
  log_dir: 'C:\\Users\\user\\AppData\\Roaming\\rMoney\\logs',
  network_mode: false,
}

// ---------------------------------------------------------------------------
// Route registration helpers
// ---------------------------------------------------------------------------

/** Register the most common API mock routes on the given page. */
export async function mockApi(page: Page, options: {
  wizardCompleted?: boolean
} = {}) {
  const { wizardCompleted = true } = options
  const BASE = 'http://127.0.0.1:8000'

  await page.route(`${BASE}/health`, route =>
    route.fulfill({ json: MOCK_HEALTH }))

  await page.route(`${BASE}/wizard/status`, route =>
    route.fulfill({ json: wizardCompleted ? MOCK_WIZARD_COMPLETE : MOCK_WIZARD_INCOMPLETE }))

  await page.route(`${BASE}/settings/`, route => {
    if (route.request().method() === 'GET')
      return route.fulfill({ json: MOCK_SETTINGS })
    return route.fulfill({ json: MOCK_SETTINGS })
  })

  await page.route(`${BASE}/settings/info`, route =>
    route.fulfill({ json: MOCK_BACKEND_INFO }))

  await page.route(`${BASE}/dashboard/`, route =>
    route.fulfill({ json: MOCK_DASHBOARD }))

  await page.route(`${BASE}/transactions/**`, async route => {
    const url = new URL(route.request().url())
    const method = route.request().method()
    const detailMatch = url.pathname.match(/\/transactions\/(\d+)$/)
    if (method === 'GET' && detailMatch) {
      const id = detailMatch[1]
      const one =
        id === '1'
          ? MOCK_TRANSACTION_DETAIL_1
          : id === '2'
            ? MOCK_TRANSACTION_DETAIL_2
            : null
      if (one) return route.fulfill({ json: one })
      return route.fulfill({ status: 404, body: '{}' })
    }
    return route.fulfill({ json: MOCK_TRANSACTIONS })
  })

  await page.route(`${BASE}/accounts/**`, route =>
    route.fulfill({ json: MOCK_ACCOUNTS }))

  await page.route(`${BASE}/categories/**`, route => {
    const url = route.request().url()
    const method = route.request().method()
    if (method === 'GET' && url.includes('/deletion-impact')) {
      return route.fulfill({
        json: {
          categories: MOCK_CATEGORIES.map(c => ({
            id: c.id,
            display_path: c.display_path ?? c.name,
          })),
        },
      })
    }
    return route.fulfill({ json: MOCK_CATEGORIES })
  })

  await page.route(`${BASE}/envelopes/**`, route => {
    const url = route.request().url()
    const method = route.request().method()
    if (method === 'GET' && url.includes('/deletion-impact')) {
      return route.fulfill({
        json: {
          envelopes: MOCK_ENVELOPES.map(e => ({
            id: e.id,
            display_path: e.display_path,
          })),
        },
      })
    }
    return route.fulfill({ json: MOCK_ENVELOPES })
  })

  await page.route(`${BASE}/recurrences/**`, route =>
    route.fulfill({ json: MOCK_RECURRENCES }))

  await page.route(`${BASE}/payees/**`, route =>
    route.fulfill({ json: [] }))

  await page.route(`${BASE}/backup/**`, route =>
    route.fulfill({ json: [] }))

  await page.route(`${BASE}/plans/**`, route =>
    route.fulfill({ json: [] }))

  await page.route(`${BASE}/import/**`, route =>
    route.fulfill({ json: { rows_total: 0, rows_valid: 0, rows_errors: [], sample: [], mapping: {} } }))
}
