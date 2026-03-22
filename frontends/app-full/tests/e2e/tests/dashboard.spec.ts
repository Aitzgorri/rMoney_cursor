import { test, expect } from '@playwright/test'
import { mockApi, MOCK_DASHBOARD } from '../fixtures/api-mocks'

test.describe('Dashboard', () => {
  test.beforeEach(async ({ page }) => {
    await mockApi(page, { wizardCompleted: true })
    await page.goto('/')
    await page.waitForLoadState('networkidle')
  })

  test('renders app layout with sidebar navigation', async ({ page }) => {
    await expect(page.getByRole('link', { name: /dashboard/i })).toBeVisible()
    await expect(page.getByRole('link', { name: /finance/i })).toBeVisible()
    await expect(page.getByRole('link', { name: /budget/i })).toBeVisible()
    await expect(page.getByRole('link', { name: /settings/i })).toBeVisible()
  })

  test('displays account balance cards', async ({ page }) => {
    for (const account of MOCK_DASHBOARD.accounts) {
      await expect(page.getByText(account.name).first()).toBeVisible()
    }
  })

  test('displays recent transactions', async ({ page }) => {
    for (const tx of MOCK_DASHBOARD.recent_transactions) {
      if (tx.notes) await expect(page.getByText(tx.notes).first()).toBeVisible()
    }
  })

  test('displays envelope budget progress bars', async ({ page }) => {
    for (const env of MOCK_DASHBOARD.envelope_budgets) {
      await expect(page.getByText(env.envelope_name).first()).toBeVisible()
    }
  })

  test('displays upcoming recurrences', async ({ page }) => {
    for (const rec of MOCK_DASHBOARD.upcoming_recurrences) {
      await expect(page.getByText(rec.last_notes as string).first()).toBeVisible()
    }
  })

  test('shows backend version in status pill', async ({ page }) => {
    await expect(page.getByText('v1.0.1')).toBeVisible()
  })

  test('opens QuickAdd modal when add button is clicked', async ({ page }) => {
    const addBtn = page.getByRole('button', { name: /add transaction/i })
    await expect(addBtn).toBeVisible()
    await addBtn.click()

    await expect(page.getByRole('dialog', { name: /quick add transaction/i })).toBeVisible()
  })

  test('closes QuickAdd modal with X button', async ({ page }) => {
    await page.getByRole('button', { name: /add transaction/i }).click()
    const dialog = page.getByRole('dialog', { name: /quick add transaction/i })
    await expect(dialog).toBeVisible()

    await page.getByRole('button', { name: /close/i }).click()
    await expect(dialog).not.toBeVisible()
  })

  test('shows offline banner when backend is unreachable', async ({ page }) => {
    await page.route('http://127.0.0.1:8000/health', route => route.abort())
    await page.goto('/')
    await expect(page.getByText(/cannot reach the backend/i)).toBeVisible()
  })

  test('navigates to finance page', async ({ page }) => {
    await page.getByRole('link', { name: /finance/i }).click()
    await expect(page).toHaveURL('/finance')
  })

  test('navigates to budget page', async ({ page }) => {
    await page.getByRole('link', { name: /budget/i }).click()
    await expect(page).toHaveURL('/budget')
  })

  test('navigates to settings page', async ({ page }) => {
    await page.getByRole('link', { name: /settings/i }).click()
    await expect(page).toHaveURL('/settings')
  })
})
