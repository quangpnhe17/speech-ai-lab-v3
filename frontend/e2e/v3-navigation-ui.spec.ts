import { test, expect } from '@playwright/test'

// Benchmark result table alignment, back navigation, and "available models only" pickers with fixed height.
// Run: E2E_FRONTEND_URL=http://localhost:5174 E2E_BACKEND_URL=http://127.0.0.1:8010 npx playwright test e2e/v3-navigation-ui.spec.ts
const FE_URL = process.env.E2E_FRONTEND_URL || 'http://localhost:5174'
const BE_URL = process.env.E2E_BACKEND_URL || 'http://127.0.0.1:8010'
const SHOTS = '../artifacts/ui-verification'

test.use({ viewport: { width: 1600, height: 900 } })

test('benchmark result columns are aligned and back buttons return to the previous screen', async ({ page, request }) => {
  const bms = (await (await request.get(`${BE_URL}/api/v3/benchmarks`)).json()).items as any[]
  const bm = bms.find((b) => b.status === 'completed')
  test.skip(!bm, 'needs a completed benchmark')

  // come from the dataset detail so "back" has in-app history
  await page.goto(`${FE_URL}/datasets/${bm.dataset_id}`)
  await expect(page.locator('.v3-page-title')).toBeVisible()
  await page.goto(`${FE_URL}/benchmarks/${bm.id}`)
  const table = page.locator('table.bm-rank-table')
  await expect(table).toBeVisible()

  // every numeric header shares its right edge with the values below it (within 2 px)
  const misaligned = await table.evaluate((t) => {
    const ths = Array.from(t.querySelectorAll('thead th')) as HTMLElement[]
    const out: string[] = []
    ths.forEach((th, i) => {
      if (!th.classList.contains('v3-num')) return
      const thR = th.getBoundingClientRect().right - parseFloat(getComputedStyle(th).paddingRight)
      const thTextR = (() => { const r = document.createRange(); r.selectNodeContents(th); return r.getBoundingClientRect().right })()
      for (const row of Array.from(t.querySelectorAll('tbody tr'))) {
        const td = row.children[i] as HTMLElement
        const r = document.createRange(); r.selectNodeContents(td)
        if (Math.abs(r.getBoundingClientRect().right - thTextR) > 2) out.push(`${th.innerText}: ${thTextR} vs ${r.getBoundingClientRect().right} (${thR})`)
      }
    })
    return out
  })
  expect(misaligned).toEqual([])
  await expect(page.locator('.v3-badge', { hasText: /Hoàn tất/ }).first()).toBeVisible()
  await page.screenshot({ path: `${SHOTS}/nav_01_benchmark_detail.png` })

  // back -> dataset detail, back -> datasets list
  await page.locator('.v3-back').click()
  await expect(page).toHaveURL(new RegExp(`/datasets/${bm.dataset_id}$`))
  // opened directly in a fresh tab (no history): back goes to the logical parent
  const fresh = await page.context().newPage()
  await fresh.goto(`${FE_URL}/datasets/${bm.dataset_id}`)
  await fresh.locator('.v3-back').click()
  await expect(fresh).toHaveURL(/\/datasets$/)
  await fresh.close()
})

test('model pickers list only available models in a fixed-height scrollable list', async ({ page, request }) => {
  const models = (await (await request.get(`${BE_URL}/api/v3/models`)).json()).items as any[]
  const ready = models.filter((m) => m.status === 'ready' && m.enabled !== false)
  const notReady = models.filter((m) => !(m.status === 'ready' && m.enabled !== false))

  await page.goto(`${FE_URL}/experiments`)
  await page.getByRole('button', { name: /Mô hình \(\d+\)/ }).click()
  const list = page.locator('.exp-model-list')
  await expect(list).toBeVisible()
  await expect(list.locator('.exp-pick-row')).toHaveCount(ready.length)
  for (const m of notReady) await expect(list.getByText(m.display_name, { exact: false })).toHaveCount(0)
  const box = await list.boundingBox()
  expect(Math.round(box!.height)).toBe(360)
  expect(await list.evaluate((el) => getComputedStyle(el).overflowY)).toBe('auto')
  if (notReady.length) await expect(page.locator('.exp-model-unavail summary')).toContainText(`${notReady.length} mô hình chưa khả dụng`)
  await page.screenshot({ path: `${SHOTS}/nav_02_model_picker.png` })
  await page.getByRole('button', { name: 'Đóng' }).click()

  // benchmark wizard step 2
  const ds = (await (await request.get(`${BE_URL}/api/v3/datasets`)).json()).items.find((d: any) => d.verified_count > 0)
  await page.goto(`${FE_URL}/datasets/${ds.id}/benchmark`)
  await page.getByRole('button', { name: /Tiếp tục/ }).first().click()
  const wl = page.locator('.bw-model-list')
  await expect(wl.locator('.bw-model-card')).toHaveCount(ready.length)
  expect(Math.round((await wl.boundingBox())!.height)).toBe(420)
  await page.screenshot({ path: `${SHOTS}/nav_03_wizard_models.png` })
  await page.locator('.v3-back').click()
  await expect(page).toHaveURL(new RegExp(`/datasets/${ds.id}$`))
})
