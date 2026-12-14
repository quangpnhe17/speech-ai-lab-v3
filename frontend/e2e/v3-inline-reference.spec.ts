import { test, expect } from '@playwright/test'
import fs from 'node:fs'
import path from 'node:path'

// The reference ("script chuẩn") can be typed/pasted next to the audio BEFORE any recognition runs, and a verified
// reference is what later makes the WER appear. No recognition is started here (a default model may be cloud).
// Run: E2E_FRONTEND_URL=http://localhost:5173 npx playwright test e2e/v3-inline-reference.spec.ts
const FE_URL = process.env.E2E_FRONTEND_URL || 'http://localhost:5173'
const WAV = path.resolve(process.cwd(), '../benchmark-data/datasets/vivos-test/audio/vivos_test_0020.wav')

// Uses the file's REAL transcript from the dataset manifest, so re-running never leaves a wrong verified reference in the DB.
const MANIFEST = path.resolve(process.cwd(), '../benchmark-data/datasets/vivos-test/manifest.jsonl')
const REF = fs.readFileSync(MANIFEST, 'utf-8').split('\n').filter(Boolean).map((l) => JSON.parse(l)).find((r) => r.id === 'vivos_test_0020').text as string

test('inline reference editor is available right after choosing a file and saves a verified reference', async ({ page }) => {
  await page.goto(`${FE_URL}/experiments?tab=upload`)
  await page.locator('input[type=file][accept*=wav]').setInputFiles(WAV)
  const box = page.getByTestId('inline-ref')
  await expect(box).toBeVisible({ timeout: 30000 })
  await expect(page.getByTestId('inline-ref-verify')).toBeDisabled() // nothing typed yet
  await box.fill(REF)
  await page.getByTestId('inline-ref-verify').click()
  await expect(page.getByText('Đã xác minh văn bản chuẩn và tính WER/CER')).toBeVisible()
  await expect(page.locator('.exp-preview-ref').getByText('Đã xác minh')).toBeVisible()
})
