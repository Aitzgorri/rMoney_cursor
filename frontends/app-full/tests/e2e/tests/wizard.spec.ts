import { test, expect } from '@playwright/test'
import { mockApi, MOCK_WIZARD_COMPLETE } from '../fixtures/api-mocks'

test.describe('First-Run Wizard', () => {
  test('redirects to /wizard when wizard is not completed', async ({ page }) => {
    await mockApi(page, { wizardCompleted: false })
    await page.goto('/')
    await expect(page).toHaveURL('/wizard')
  })

  test('wizard page renders all 3 steps', async ({ page }) => {
    await mockApi(page, { wizardCompleted: false })
    await page.goto('/wizard')

    // Step 0 — Welcome
    await expect(page.getByText('Welcome to rMoney')).toBeVisible()
    await expect(page.getByRole('button', { name: /get started/i })).toBeVisible()

    // Step 1 — Language & Region
    await page.getByRole('button', { name: /get started/i }).click()
    await page.getByText('Language & Region').waitFor({ state: 'visible' })
    await page.waitForTimeout(250)

    // Step 2 — Currency
    await page.getByRole('button', { name: /next/i }).first().click()
    await page.getByText('Base Currency').waitFor({ state: 'visible' })
    await page.waitForTimeout(250)

    // Step 3 — Network/Access Mode (has "Finish setup" instead of "Next")
    await page.getByRole('button', { name: /next/i }).first().click()
    await page.getByText('Access Mode').waitFor({ state: 'visible' })
    await page.waitForTimeout(250)
    await expect(page.getByRole('button', { name: /finish setup/i })).toBeVisible({ timeout: 3000 })
  })

  test('can navigate backwards through wizard steps', async ({ page }) => {
    await mockApi(page, { wizardCompleted: false })
    await page.goto('/wizard')

    await page.getByRole('button', { name: /get started/i }).click()
    await page.getByText('Language & Region').waitFor({ state: 'visible' })
    await page.waitForTimeout(250)
    await page.getByRole('button', { name: /next/i }).first().click()
    await page.getByText('Base Currency').waitFor({ state: 'visible' })
    await page.waitForTimeout(250)
    // Should now be on step 2 (currency). Go back.
    await page.getByRole('button', { name: /back/i }).first().click()
    await expect(page.getByText('Language & Region')).toBeVisible({ timeout: 3000 })
  })

  test('completing wizard posts to /wizard/complete and redirects to /', async ({ page }) => {
    const BASE = 'http://127.0.0.1:8000'
    await mockApi(page, { wizardCompleted: false })

    let postedBody: unknown
    await page.route(`${BASE}/wizard/complete`, async route => {
      postedBody = JSON.parse(route.request().postData() ?? '{}')
      await route.fulfill({ json: { success: true } })
    })
    // After wizard completes, the app checks status again → returns completed
    await page.route(`${BASE}/wizard/status`, route =>
      route.fulfill({ json: MOCK_WIZARD_COMPLETE }))

    await page.goto('/wizard')

    // Walk through all 3 steps (wait for transitions between each)
    await page.getByRole('button', { name: /get started/i }).click()
    await page.getByText('Language & Region').waitFor({ state: 'visible' })
    await page.waitForTimeout(250)
    await page.getByRole('button', { name: /next/i }).first().click()
    await page.getByText('Base Currency').waitFor({ state: 'visible' })
    await page.waitForTimeout(250)
    await page.getByRole('button', { name: /next/i }).first().click()
    await page.getByText('Access Mode').waitFor({ state: 'visible' })
    await page.waitForTimeout(250)
    // Step 3 (Access Mode) has "Finish setup" not "Next"
    await page.getByRole('button', { name: /finish setup/i }).click()
    // Wait for the Done screen (step 4)
    await expect(page.getByText("You're all set!")).toBeVisible({ timeout: 5000 })
    expect(postedBody).toBeTruthy()
    // Click the final "Open rMoney" button to navigate to dashboard
    await page.getByRole('button', { name: /open rmoney/i }).click()
    await page.waitForURL('/', { timeout: 5000 })
  })

  test('does not redirect to wizard when already completed', async ({ page }) => {
    await mockApi(page, { wizardCompleted: true })
    await page.goto('/')
    await expect(page).not.toHaveURL('/wizard')
    // The sidebar nav should be visible (app layout rendered)
    await expect(page.getByRole('navigation')).toBeVisible()
  })
})
