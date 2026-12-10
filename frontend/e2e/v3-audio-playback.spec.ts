import { test, expect } from '@playwright/test'

// Audio samples can be listened to directly from dataset lists (row play button + shared player bar).
// Run: E2E_FRONTEND_URL=http://localhost:5174 E2E_BACKEND_URL=http://127.0.0.1:8010 npx playwright test e2e/v3-audio-playback.spec.ts
const FE_URL = process.env.E2E_FRONTEND_URL || 'http://localhost:5174'
const BE_URL = process.env.E2E_BACKEND_URL || 'http://127.0.0.1:8010'

test('play / pause / switch samples from dataset detail and evaluated repository', async ({ page, request }) => {
  const datasets = (await (await request.get(`${BE_URL}/api/v3/datasets`)).json()).items as any[]
  const ds = datasets.filter((d) => d.audio_count >= 2).sort((a, b) => b.audio_count - a.audio_count)[0]
  test.skip(!ds, 'needs a dataset with at least 2 samples')

  await page.goto(`${FE_URL}/datasets/${ds.id}`)
  await page.locator('.v3-tab', { hasText: 'Danh sách âm thanh' }).click()
  const rows = page.locator('.v3-table tbody tr')
  await expect(rows.first()).toBeVisible()

  // play first sample: bar appears, time advances (audio really plays)
  const first = rows.nth(0)
  const firstName = (await first.locator('td').nth(1).innerText()).trim()
  await first.getByRole('button', { name: /^Nghe / }).click()
  const bar = page.locator('.apbar')
  await expect(bar).toBeVisible()
  await expect(bar.locator('.apbar-name')).toHaveText(firstName)
  await expect(first).toHaveClass(/row-playing/)
  await expect.poll(async () => Number(await bar.locator('.apbar-seek').inputValue()), { timeout: 10_000 }).toBeGreaterThan(0.3)

  // pause from the row
  await first.getByRole('button', { name: /^Tạm dừng / }).click()
  await page.waitForTimeout(400) // let the last timeupdate after pause arrive
  const t1 = Number(await bar.locator('.apbar-seek').inputValue())
  await page.waitForTimeout(800)
  expect(Math.abs(Number(await bar.locator('.apbar-seek').inputValue()) - t1)).toBeLessThan(0.05)

  // switching rows replaces the clip
  const second = rows.nth(1)
  const secondName = (await second.locator('td').nth(1).innerText()).trim()
  await second.getByRole('button', { name: /^Nghe / }).click()
  await expect(bar.locator('.apbar-name')).toHaveText(secondName)
  await expect(second).toHaveClass(/row-playing/)
  await expect(first).not.toHaveClass(/row-playing/)
  await page.screenshot({ path: '../artifacts/ui-verification/audio_01_dataset_detail.png' })

  // close the bar
  await bar.getByTitle('Đóng trình phát').click()
  await expect(bar).toBeHidden()

  // evaluated audio repository tab on the datasets list
  await page.goto(`${FE_URL}/datasets`)
  await page.locator('.v3-tab', { hasText: 'Kho âm thanh đã đánh giá' }).click()
  const repoRow = page.locator('.v3-table tbody tr').first()
  await repoRow.getByRole('button', { name: /^Nghe / }).click()
  await expect(bar).toBeVisible()
  await expect.poll(async () => Number(await bar.locator('.apbar-seek').inputValue()), { timeout: 10_000 }).toBeGreaterThan(0.3)
  await page.screenshot({ path: '../artifacts/ui-verification/audio_02_repository.png' })
})
