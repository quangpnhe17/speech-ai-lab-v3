import { test, expect } from '@playwright/test'

// Confirmations use the app's own dialog, never the browser's native confirm/alert.
// Only the cancel paths are exercised (no data deleted, no cloud call made).
// Run: E2E_FRONTEND_URL=http://localhost:5174 E2E_BACKEND_URL=http://127.0.0.1:8010 npx playwright test e2e/v3-confirm-dialog.spec.ts
const FE_URL = process.env.E2E_FRONTEND_URL || 'http://localhost:5174'
const BE_URL = process.env.E2E_BACKEND_URL || 'http://127.0.0.1:8010'

test('custom confirm dialog replaces native dialogs (cancel paths)', async ({ page, request }) => {
  page.on('dialog', async (d) => {
    await d.dismiss()
    throw new Error(`native ${d.type()} dialog shown: ${d.message()}`)
  })
  const dlg = page.locator('[role="alertdialog"]')

  // 1) archive dataset (danger): Enter on the default-focused "Hủy" must NOT archive
  const ds = (await (await request.get(`${BE_URL}/api/v3/datasets`)).json()).items[0]
  await page.goto(`${FE_URL}/datasets/${ds.id}`)
  await page.getByRole('button', { name: /Xóa bộ dữ liệu/ }).click()
  await expect(dlg).toBeVisible()
  await expect(dlg).toContainText(`Lưu trữ bộ dữ liệu "${ds.name}"?`)
  await page.screenshot({ path: '../artifacts/ui-verification/confirm_01_danger.png' })
  await page.keyboard.press('Enter')
  await expect(dlg).toBeHidden()
  await expect(page).toHaveURL(new RegExp(`/datasets/${ds.id}$`))
  const still = (await (await request.get(`${BE_URL}/api/v3/datasets`)).json()).items.map((d: any) => d.id)
  expect(still).toContain(ds.id)

  // 2) cloud model test (warning): Escape cancels, nothing is sent
  await page.goto(`${FE_URL}/models`)
  await page.locator('text=Gemini').first().click()
  await page.getByRole('button', { name: /Kiểm tra mô hình/ }).first().click()
  await expect(dlg).toBeVisible()
  await expect(dlg).toContainText('Kiểm tra mô hình Cloud')
  await page.screenshot({ path: '../artifacts/ui-verification/confirm_02_warning.png' })
  await page.keyboard.press('Escape')
  await expect(dlg).toBeHidden()

  // 3) live recording with a cloud model: dialog lists the cloud solutions; cancel = no recording
  await page.goto(`${FE_URL}/experiments`)
  await page.evaluate(() => localStorage.setItem('speechlab.v3.experiments.selection',
    JSON.stringify({ models: ['gemini'], techs: { gemini: [] } })))
  await page.reload()
  await page.getByRole('button', { name: 'Bắt đầu ghi' }).click()
  await expect(dlg).toBeVisible()
  await expect(dlg.locator('li')).toContainText(['Gemini · RAW'])
  await dlg.getByRole('button', { name: 'Hủy' }).click()
  await expect(dlg).toBeHidden()
  await expect(page.locator('.lrb-status')).toHaveText(/Sẵn sàng ghi/)
})
