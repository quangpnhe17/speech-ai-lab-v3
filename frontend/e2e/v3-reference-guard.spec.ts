import { test, expect } from '@playwright/test'

// Every evaluated run shows its WER (including 0% matches), and verifying a reference that is just one
// model's unedited output asks for confirmation instead of silently biasing the comparison.
// Run: E2E_FRONTEND_URL=http://localhost:5174 E2E_BACKEND_URL=http://127.0.0.1:8010 npx playwright test e2e/v3-reference-guard.spec.ts
const FE_URL = process.env.E2E_FRONTEND_URL || 'http://localhost:5174'
const BE_URL = process.env.E2E_BACKEND_URL || 'http://127.0.0.1:8010'

test('WER badge on every evaluated card; unedited model output as reference triggers a warning', async ({ page, request }) => {
  const sessions = (await (await request.get(`${BE_URL}/api/v3/experiments`)).json()).items as any[]
  // a session whose verified reference equals one run's output (WER 0) and has other runs too
  let target: any = null
  for (const s of sessions.slice(0, 15)) {
    const d = await (await request.get(`${BE_URL}/api/v3/experiments/${s.id}`)).json()
    const evals = (d.runs || []).filter((r: any) => r.evaluation)
    if (evals.length >= 2 && evals.some((r: any) => r.evaluation.wer === 0) && evals.some((r: any) => r.evaluation.wer > 0)) {
      target = d
      break
    }
  }
  test.skip(!target, 'needs a session with a 0% and a >0% evaluated run')

  await page.goto(`${FE_URL}/experiments?session=${target.id}`)
  const cards = page.locator('.exp-card')
  await expect(cards).toHaveCount(target.runs.length)
  for (const r of target.runs.filter((x: any) => x.evaluation)) {
    const card = cards.filter({ hasText: r.solution_label })
    await expect(card.locator('.v3-badge', { hasText: `WER ${r.evaluation.wer}%` })).toBeVisible()
  }
  await expect(page.locator('.v3-badge', { hasText: 'khớp hoàn toàn' }).first()).toBeVisible()
  await page.screenshot({ path: '../artifacts/ui-verification/ref_01_wer_badges.png' })

  // put a model's exact output in the reference box and try to verify
  const zero = target.runs.find((r: any) => r.evaluation?.wer === 0)
  const before = (await (await request.get(`${BE_URL}/api/v3/audio/${target.audio_sample_id}`)).json()).references?.length
  await page.locator('.v3-tab', { hasText: 'Văn bản chuẩn & đánh giá' }).click()
  await page.locator('textarea.v3-input').first().fill(zero.processed_text || zero.raw_text)
  await page.getByRole('button', { name: /Xác minh & Tính điểm/ }).click()
  const dlg = page.locator('[role="alertdialog"]')
  await expect(dlg).toContainText('trùng 100% với kết quả của mô hình')
  await expect(dlg.locator('li').first()).toContainText(zero.solution_label)
  await page.screenshot({ path: '../artifacts/ui-verification/ref_02_unedited_warning.png' })
  await dlg.getByRole('button', { name: 'Quay lại sửa' }).click()
  await expect(dlg).toBeHidden()
  const after = (await (await request.get(`${BE_URL}/api/v3/audio/${target.audio_sample_id}`)).json()).references?.length
  expect(after).toBe(before) // nothing was saved
})
