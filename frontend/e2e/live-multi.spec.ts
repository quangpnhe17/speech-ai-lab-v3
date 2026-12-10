import { test, expect } from '@playwright/test'
import fs from 'node:fs'
import path from 'node:path'

// Live recognition with several engines: real backend, real Parakeet, Chromium fake microphone (VIVOS clip).
const mic = JSON.parse(fs.readFileSync(path.resolve('e2e/fixtures/fake_mic.json'), 'utf-8'))
const API = process.env.E2E_API_URL || 'http://127.0.0.1:8000'

test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => {
    if (!localStorage.getItem('uiLocale')) localStorage.setItem('uiLocale', 'en')
  })
})

test('live: one engine full width, transcript live, measured comparison, shared recording, WER after reference', async ({ page }) => {
  await page.goto('/live')
  await expect(page.getByTestId('engine-check-parakeet-ctc-0.6b-vi')).toBeVisible()
  // the engine picker exists once on the page
  await expect(page.getByTestId('engine-select')).toHaveCount(1)
  await expect(page.getByTestId('view-times').locator('input')).toBeChecked()
  await expect(page.getByTestId('view-chunks').locator('input')).toBeChecked()
  await expect(page.locator('.cards')).toHaveAttribute('data-cols', '1')

  await page.getByTestId('btn-start').click()
  await expect(page.getByTestId('rec-state')).toHaveAttribute('data-state', 'recording', { timeout: 120_000 })
  const card = page.getByTestId('engine-card-parakeet-ctc-0.6b-vi')
  await expect(card.getByTestId('engine-status-parakeet-ctc-0.6b-vi')).toHaveAttribute('data-status', 'running')
  // text appears while still recording; timestamps + segment list shown by default
  await expect(card.locator('.para').first()).toBeVisible({ timeout: 60_000 })
  await expect(card.locator('.chunk').first()).toBeVisible()
  const row = page.getByTestId('cmp-row-parakeet-ctc-0.6b-vi')
  await expect(row.locator('[data-col="first"]')).not.toHaveText('—')
  await expect(row.locator('[data-col="rtf"]')).toContainText('×')
  await page.waitForTimeout(15_000)
  await page.getByTestId('btn-stop').click()
  await expect(page.getByTestId('after-stop')).toBeVisible({ timeout: 120_000 })
  await expect(card.getByTestId('engine-status-parakeet-ctc-0.6b-vi')).toHaveAttribute('data-status', 'completed')
  expect(Number(await row.locator('[data-col="words"]').innerText())).toBeGreaterThan(10)
  await expect(row.locator('[data-col="wer"]')).toHaveText('—') // no reference yet: no fake accuracy
  await page.getByTestId('live-reference').fill(mic.reference)
  await page.getByTestId('btn-evaluate').click()
  await expect(row.locator('[data-col="wer"]')).toContainText('%')
  const src = await page.getByTestId('player').getAttribute('src')
  expect(src).toContain('/audio')
  await page.screenshot({ path: 'test-results/live-1-engine.png', fullPage: true })
})

test('live: a second engine that cannot run is isolated; columns follow the selection', async ({ page }) => {
  // The UI is told Gemini is available (only the models list is altered); the REAL backend still refuses it
  // (no key on this machine), which exercises per-engine isolation end to end.
  await page.route('**/api/models', async (route) => {
    const r = await route.fetch()
    const list = await r.json()
    for (const m of list) if (m.id === 'gemini') Object.assign(m, { configured: true })
    await route.fulfill({ response: r, json: list })
  })
  await page.setViewportSize({ width: 1700, height: 1000 })
  await page.goto('/live')
  // every ready engine is selected by default
  await expect(page.getByTestId('engine-check-gemini').locator('input')).toBeChecked()
  await expect(page.locator('.cards')).toHaveAttribute('data-cols', '2')
  await page.getByTestId('btn-start').click()
  await page.getByRole('button', { name: 'Continue' }).click() // cloud consent
  await expect(page.getByTestId('rec-state')).toHaveAttribute('data-state', 'recording', { timeout: 120_000 })
  await expect(page.getByTestId('engine-status-gemini')).toHaveAttribute('data-status', 'ineligible')
  const pk = page.getByTestId('engine-card-parakeet-ctc-0.6b-vi')
  await expect(pk.locator('.para').first()).toBeVisible({ timeout: 60_000 })
  await expect(page.getByTestId('engine-card-gemini')).toContainText(/not configured|GEMINI_API_KEY/i)
  // expand one engine to full width and back
  await page.getByTestId('engine-expand-parakeet-ctc-0.6b-vi').click()
  await expect(page.locator('.cards')).toHaveAttribute('data-cols', '1')
  await page.getByTestId('engine-expand-parakeet-ctc-0.6b-vi').click()
  await expect(page.locator('.cards')).toHaveAttribute('data-cols', '2')
  await page.screenshot({ path: 'test-results/live-2-engines.png', fullPage: true })
  await page.getByTestId('btn-stop').click()
  await expect(page.getByTestId('after-stop')).toBeVisible({ timeout: 120_000 })
  await expect(page.getByTestId('engine-status-parakeet-ctc-0.6b-vi')).toHaveAttribute('data-status', 'completed')
  await expect(page.getByTestId('rec-state')).not.toHaveAttribute('data-state', 'error')
})

test('live: per-engine settings are separate from the shared baseline and reach the backend', async ({ page, request }) => {
  await page.goto('/live')
  // short setup column; details live in a dialog
  await page.getByTestId('btn-advanced').click()
  await expect(page.getByTestId('cfg-repair').locator('input')).not.toBeChecked() // baseline
  await page.getByTestId('cfg-close').click()
  await page.getByTestId('engine-cfg-parakeet-ctc-0.6b-vi').click() // per-engine settings from the engine chip
  await page.getByTestId('cfg-own').click()
  await page.getByTestId('cfg-repair').click()
  await page.screenshot({ path: 'test-results/live-config-dialog.png' })
  await page.getByTestId('cfg-close').click()
  await expect(page.getByTestId('engine-card-parakeet-ctc-0.6b-vi')).toContainText('own settings')
  await page.getByTestId('btn-start').click()
  await expect(page.getByTestId('rec-state')).toHaveAttribute('data-state', 'recording', { timeout: 120_000 })
  await page.waitForTimeout(4000)
  await page.getByTestId('btn-stop').click()
  await expect(page.getByTestId('after-stop')).toBeVisible({ timeout: 120_000 })
  const rid = (await page.getByTestId('player').getAttribute('src'))!.split('/recordings/')[1].split('/')[0]
  const meta = await (await request.get(`${API}/api/recordings/${rid}`)).json()
  const tgt = meta.targets.find((x: any) => x.id === 'parakeet-ctc-0.6b-vi')
  expect(tgt.postprocessing.repair_boundaries).toBe(true)
  expect(tgt.preprocessing.normalize).toBe('none')
  // reset for other tests
  await page.evaluate(() => localStorage.removeItem('live.engines.v4'))
})
