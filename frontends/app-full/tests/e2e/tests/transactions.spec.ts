import { test, expect } from '@playwright/test'
import { mockApi, MOCK_ACCOUNTS, MOCK_DASHBOARD } from '../fixtures/api-mocks'

const BASE = 'http://127.0.0.1:8000'

/** Dashboard uses the same transaction dialog as Finance (`TransactionFormModal`). */
function txDialog(page: import('@playwright/test').Page) {
  return page.getByRole('dialog', { name: /new transaction|edit transaction/i })
}

test.describe('Dashboard — add transaction', () => {
  test.beforeEach(async ({ page }) => {
    await mockApi(page, { wizardCompleted: true })
    await page.goto('/')
  })

  test('can add an expense transaction', async ({ page }) => {
    let postedBody: unknown
    await page.route(`${BASE}/transactions/`, async route => {
      if (route.request().method() === 'POST') {
        postedBody = JSON.parse(route.request().postData() ?? '{}')
        return route.fulfill({
          json: {
            id: 99,
            date: '2025-03-21',
            amount: '12.50',
            currency: 'EUR',
            type: 'expense',
            account_id: 1,
            notes: 'Test',
            category_id: null,
            envelope_id: null,
            payee_id: null,
            recurrence_id: null,
            counterparty_account_id: null,
            created_at: '2025-01-01T00:00:00',
            updated_at: '2025-01-01T00:00:00',
          },
        })
      }
      return route.continue()
    })

    await page.getByRole('button', { name: /add transaction/i }).click()
    const dialog = txDialog(page)
    await expect(dialog).toBeVisible()

    await dialog.getByRole('button', { name: 'Expense', exact: true }).click()
    await dialog.getByPlaceholder('0.00').fill('12.50')
    await dialog.getByRole('button', { name: /add expense/i }).click()

    expect((postedBody as { type: string }).type).toBe('expense')
    expect((postedBody as { amount: string }).amount).toMatch('12.5')
  })

  test('can add an income transaction', async ({ page }) => {
    let postedBody: unknown
    await page.route(`${BASE}/transactions/`, async route => {
      if (route.request().method() === 'POST') {
        postedBody = JSON.parse(route.request().postData() ?? '{}')
        return route.fulfill({
          json: {
            id: 100,
            date: '2025-03-21',
            amount: '2800.00',
            currency: 'EUR',
            type: 'income',
            account_id: 1,
            notes: 'Salary',
            category_id: null,
            envelope_id: null,
            payee_id: null,
            recurrence_id: null,
            counterparty_account_id: null,
            created_at: '2025-01-01T00:00:00',
            updated_at: '2025-01-01T00:00:00',
          },
        })
      }
      return route.continue()
    })

    await page.getByRole('button', { name: /add transaction/i }).click()
    const dialog = txDialog(page)

    await dialog.getByRole('button', { name: 'Income', exact: true }).click()
    await dialog.getByPlaceholder('0.00').fill('2800')
    await dialog.getByRole('button', { name: /add income/i }).click()

    expect((postedBody as { type: string }).type).toBe('income')
  })

  test('submit button is disabled when amount is empty', async ({ page }) => {
    await page.getByRole('button', { name: /add transaction/i }).click()
    const dialog = txDialog(page)
    const submitBtn = dialog.getByRole('button', { name: /add expense/i })
    await expect(submitBtn).toBeDisabled()
  })

  test('shows error message when API returns an error', async ({ page }) => {
    await page.route(`${BASE}/transactions/`, route =>
      route.fulfill({ status: 422, body: 'Validation error' }))

    await page.getByRole('button', { name: /add transaction/i }).click()
    const dialog = txDialog(page)

    await dialog.getByPlaceholder('0.00').fill('10')
    await dialog.getByRole('button', { name: /add expense/i }).click()

    await expect(dialog.getByRole('alert')).toBeVisible()
  })

  test('shows empty state when no accounts exist', async ({ page }) => {
    await page.route(`${BASE}/accounts/**`, route =>
      route.fulfill({ json: [] }))
    await page.route(`${BASE}/dashboard/`, route =>
      route.fulfill({
        json: {
          ...MOCK_DASHBOARD,
          accounts: [],
          recent_transactions: [],
          envelope_budgets: [],
          upcoming_recurrences: [],
        },
      }))

    await page.reload()
    await page.waitForLoadState('networkidle')
    await page.getByRole('button', { name: /add transaction/i }).click()
    const dialog = txDialog(page)
    await expect(dialog.getByText(/create an account before adding transactions/i)).toBeVisible()
  })
})

test.describe('Finance Page — Transactions Tab', () => {
  test.beforeEach(async ({ page }) => {
    await mockApi(page, { wizardCompleted: true })
    await page.goto('/finance')
    await page.waitForLoadState('networkidle')
  })

  test('shows transactions tab by default', async ({ page }) => {
    await expect(page.getByRole('tab', { name: /transactions/i })).toBeVisible()
  })

  test('lists existing transactions', async ({ page }) => {
    await expect(page.getByText('Groceries')).toBeVisible()
  })

  test('can search transactions', async ({ page }) => {
    const searchInput = page.getByPlaceholder(/search notes/i)
    await expect(searchInput).toBeVisible()
    await searchInput.fill('Grocery')
    await expect(searchInput).toHaveValue('Grocery')
  })

  test('can open delete confirmation dialog', async ({ page }) => {
    const deleteBtn = page.getByRole('button', { name: /delete transaction/i }).first()
    await expect(deleteBtn).toBeVisible()
    await deleteBtn.click()
    await expect(page.getByRole('dialog')).toBeVisible()
  })

  test('delete confirmation cancel does not delete', async ({ page }) => {
    await page.route(`${BASE}/transactions/**`, route => {
      if (route.request().method() === 'DELETE') {
        throw new Error('Should not have called DELETE')
      }
      return route.continue()
    })

    await page.getByRole('button', { name: /delete transaction/i }).first().click()
    const confirmDialog = page.getByRole('dialog')
    await confirmDialog.getByRole('button', { name: /cancel/i }).click()
    await expect(confirmDialog).not.toBeVisible()
  })

  test('switches to accounts tab', async ({ page }) => {
    await page.getByRole('tab', { name: /accounts/i }).click()
    await expect(page.getByText('Checking')).toBeVisible()
    await expect(page.getByText('Savings')).toBeVisible()
  })
})

test.describe('Finance Page — Accounts Tab', () => {
  test.beforeEach(async ({ page }) => {
    await mockApi(page, { wizardCompleted: true })
    await page.goto('/finance')
    await page.waitForLoadState('networkidle')
    await page.getByRole('tab', { name: /accounts/i }).click()
  })

  test('lists mock accounts', async ({ page }) => {
    for (const acc of MOCK_ACCOUNTS) {
      await expect(page.getByText(acc.name)).toBeVisible()
    }
  })

  test('can open add account modal', async ({ page }) => {
    await page.getByRole('button', { name: /add account/i }).click()
    await expect(page.getByRole('dialog')).toBeVisible()
  })
})
