import { test, expect, type Page } from '@playwright/test'
import { mockApi } from '../fixtures/api-mocks'
import path from 'path'
import { fileURLToPath } from 'url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const BASE = 'http://127.0.0.1:8000'

/** Create a minimal CSV file buffer for upload tests. */
function csvBuffer(): Buffer {
  return Buffer.from(
    'date,amount,type,notes\n2025-03-15,45.00,expense,Groceries\n2025-03-14,2800.00,income,Salary\n',
    'utf-8',
  )
}

async function navigateToImportTab(page: Page) {
  await mockApi(page, { wizardCompleted: true })

  await page.route(`${BASE}/import/preview`, route =>
    route.fulfill({
      json: {
        rows_total: 2,
        rows_valid: 2,
        rows_errors: [],
        sample: [
          { date: '2025-03-15', amount: '45.00', type: 'expense', notes: 'Groceries' },
        ],
        mapping: { date: 'date', amount: 'amount', type: 'type', notes: 'notes' },
      },
    }),
  )
  await page.route(`${BASE}/import/confirm`, route =>
    route.fulfill({ json: { imported: 2, skipped: 0, errors: 0 } }))

  await page.goto('/settings')
  await page.waitForLoadState('networkidle')
  await page.getByRole('tab', { name: /data/i }).click()
}

test.describe('Settings — Import CSV', () => {
  test('data tab is visible on settings page', async ({ page }) => {
    await mockApi(page, { wizardCompleted: true })
    await page.goto('/settings')
    await expect(page.getByRole('tab', { name: /data/i })).toBeVisible()
  })

  test('shows import section on data tab', async ({ page }) => {
    await navigateToImportTab(page)
    await expect(page.getByText('Import', { exact: true })).toBeVisible()
  })

  test('shows file upload input', async ({ page }) => {
    await navigateToImportTab(page)
    const fileInput = page.locator('input[type="file"]')
    await expect(fileInput).toBeAttached()
  })

  test('can upload a CSV file and see preview', async ({ page }) => {
    await navigateToImportTab(page)

    const fileInput = page.locator('input[type="file"]')
    await fileInput.setInputFiles({
      name: 'test-import.csv',
      mimeType: 'text/csv',
      buffer: csvBuffer(),
    })

    // After upload, the preview step should appear
    await expect(page.getByText(/valid|preview|row/i).first()).toBeVisible({ timeout: 5000 })
  })

  test('can trigger backup from data tab', async ({ page }) => {
    await mockApi(page, { wizardCompleted: true })

    let backupCalled = false
    await page.route(`${BASE}/backup/**`, route => {
      if (route.request().method() === 'POST') {
        backupCalled = true
        return route.fulfill({ json: { path: 'rmoney-backup-2025-03-21.db', size: 102400 } })
      }
      return route.fulfill({ json: [] })
    })

    await page.goto('/settings')
    await page.getByRole('tab', { name: /data/i }).click()

    const backupBtn = page.getByRole('button', { name: /create backup now/i })
    await expect(backupBtn).toBeVisible({ timeout: 5000 })
    await backupBtn.click()
    await page.waitForTimeout(500) // Let mutation resolve
    expect(backupCalled).toBe(true)
    expect(backupCalled).toBe(true)
  })
})

test.describe('Settings — General and About tabs', () => {
  test.beforeEach(async ({ page }) => {
    await mockApi(page, { wizardCompleted: true })
    await page.goto('/settings')
    await page.waitForLoadState('networkidle')
  })

  test('general tab shows base currency field', async ({ page }) => {
    await expect(page.getByRole('tab', { name: /general/i })).toBeVisible()
    await expect(page.getByText(/base currency/i)).toBeVisible()
  })

  test('about tab shows backend version', async ({ page }) => {
    await page.getByRole('tab', { name: /about/i }).click()
    await expect(page.getByText('0.1.0').first()).toBeVisible()
  })

  test('about tab shows db path', async ({ page }) => {
    await page.getByRole('tab', { name: /about/i }).click()
    await expect(page.getByText(/rmoney\.db/i)).toBeVisible()
  })

  test('connection tab shows backend URL input', async ({ page }) => {
    await page.getByRole('tab', { name: /connection/i }).click()
    await expect(page.locator('input[type="url"]')).toBeVisible()
  })
})
