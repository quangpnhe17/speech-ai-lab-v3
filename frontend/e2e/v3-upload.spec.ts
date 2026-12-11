import { test, expect } from '@playwright/test'
import path from 'node:path'

// Upload an audio file on the Experiments screen, recognise it with the default local model, see the result
// and the captured-audio quality. Run:
// E2E_FRONTEND_URL=http://localhost:5174 E2E_BACKEND_URL=http://127.0.0.1:8010 npx playwright test e2e/v3-upload.spec.ts
const FE_URL = process.env.E2E_FRONTEND_URL || 'http://localhost:5174'
const FILE = path.resolve('e2e/fixtures/fake_mic_48k.wav') // Vietnamese VIVOS clip, 48 kHz stereo

test('upload a WAV file and recognise it', async ({ page }) => {
  await page.goto(`${FE_URL}/experiments`)
  await page.locator('.v3-tab', { hasText: 'Tải file âm thanh' }).click()
  await page.locator('input[type=file]').setInputFiles(FILE)
  await expect(page.locator('text=Đã tải file "fake_mic_48k.wav"')).toBeVisible({ timeout: 60_000 })
  await page.getByRole('button', { name: /Bắt đầu nhận diện/ }).click()
  const card = page.locator('.exp-card').first()
  await expect(card.locator('.v3-badge', { hasText: 'Hoàn tất' })).toBeVisible({ timeout: 120_000 })
  await expect(card.locator('.v3-badge', { hasText: 'Batch' })).toBeVisible()
  expect((await card.locator('.exp-card-body').innerText()).trim().length).toBeGreaterThan(5)
  await expect(page.locator('.exp-aq-chip')).toBeVisible()
  await page.screenshot({ path: '../artifacts/ui-verification/upload_01_result.png' })
})
