import { test, expect } from '@playwright/test'

// Model + per-model configuration selection on the Experiments screen survives a page reload (localStorage).
// Run: E2E_FRONTEND_URL=http://localhost:5174 npx playwright test e2e/v3-selection-persist.spec.ts
const FE_URL = process.env.E2E_FRONTEND_URL || 'http://localhost:5174'
const KEY = 'speechlab.v3.experiments.selection'

async function chips(page: any): Promise<string[]> {
  return (await page.locator('.exp-chips-bar .v3-badge').allInnerTexts()).map((t: string) => t.trim()).sort()
}

test('selected models and their technique configuration are restored after reload', async ({ page }) => {
  await page.goto(`${FE_URL}/experiments`)
  await page.waitForSelector('.exp-transcript-grid')
  await expect(page.getByRole('button', { name: /Mô hình \(1\)/ })).toBeVisible()

  // add PhoWhisper
  await page.getByRole('button', { name: /Mô hình \(1\)/ }).click()
  await page.locator('.exp-pick-row', { hasText: 'PhoWhisper' }).locator('input[type=checkbox]').check()
  await page.getByRole('button', { name: 'Đóng' }).click()

  // enable B (Chuẩn hóa âm lượng) for Parakeet
  await page.getByRole('button', { name: /Cấu hình \(/ }).click()
  await page.locator('.v3-modal').getByText('Parakeet Vietnamese (ONNX)', { exact: true }).click()
  await page.locator('.exp-pick-row', { hasText: 'Chuẩn hóa âm lượng' }).locator('input[type=checkbox]').check()
  await page.getByRole('button', { name: 'Áp dụng cấu hình' }).click()

  const before = await chips(page)
  expect(before).toEqual(['Parakeet Vietnamese (ONNX) · B', 'PhoWhisper · RAW'])
  expect(JSON.parse((await page.evaluate((k) => localStorage.getItem(k), KEY)) || '{}').techs).toEqual({
    'parakeet-ctc-0.6b-vi-onnx': ['audio_normalize'],
    phowhisper: [],
  })

  await page.reload()
  await page.waitForSelector('.exp-transcript-grid')
  await expect(page.getByRole('button', { name: /Mô hình \(2\)/ })).toBeVisible()
  await expect.poll(() => chips(page)).toEqual(before)
  // one cell per restored solution
  await expect(page.locator('.exp-card')).toHaveCount(2)

  // stale/unknown entries are dropped safely; corrupted JSON resets to the default
  await page.evaluate((k) => localStorage.setItem(k, JSON.stringify({ models: ['no-such-model', 'phowhisper'], techs: { phowhisper: ['not-a-technique'] } })), KEY)
  await page.reload()
  await expect.poll(() => chips(page)).toEqual(['PhoWhisper · RAW'])
  await page.evaluate((k) => localStorage.setItem(k, '{broken'), KEY)
  await page.reload()
  await expect(page.getByRole('button', { name: /Mô hình \(1\)/ })).toBeVisible()
})
