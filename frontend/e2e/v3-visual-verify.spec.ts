import { test, expect } from '@playwright/test'
import fs from 'fs'
import path from 'path'

// Visual verification of the 11 official mockups (design/*.png, 1672×941) against the LIVE V3 app.
// Data shown is real (benchmarks and experiments actually run on this machine); nothing is injected.
// Run: E2E_FRONTEND_URL=http://localhost:5174 E2E_BACKEND_URL=http://127.0.0.1:8010 npx playwright test e2e/v3-visual-verify.spec.ts
const OUT_DIR = path.resolve(process.cwd(), '../artifacts/ui-verification')
const BE_URL = process.env.E2E_BACKEND_URL || 'http://127.0.0.1:8010'
const FE_URL = process.env.E2E_FRONTEND_URL || 'http://localhost:5174'
fs.mkdirSync(OUT_DIR, { recursive: true })

async function shot(page: any, name: string) {
  await page.waitForTimeout(700) // let ECharts finish its entry animation
  await page.screenshot({ path: path.join(OUT_DIR, `${name}.png`) })
}

test.describe('Speech AI Lab V3 — Visual Verification (11 mockups, 1672×941)', () => {
  test.use({ viewport: { width: 1672, height: 941 } })

  test('captures every mockup state from the live application', async ({ page, request }) => {
    const health = await request.get(`${BE_URL}/api/health`)
    expect(health.ok()).toBeTruthy()

    const datasets = (await (await request.get(`${BE_URL}/api/v3/datasets`)).json()).items as any[]
    const benchDs = datasets.find((d) => d.benchmark_count > 0) || datasets[0]
    const sessions = (await (await request.get(`${BE_URL}/api/v3/experiments`)).json()).items as any[]
    const multiSession = sessions.find((s) => (s.run_count || s.runs?.length || 0) >= 2) || sessions[0]

    // SCR-01.1 – 01.5 Dashboard, scoped to the benchmarked dataset
    await page.goto(`${FE_URL}/`)
    await page.waitForSelector('.v3-sidebar')
    expect(await page.locator('.v3-nav-item').count()).toBe(6)
    const dsSelect = page.locator('.v3-filter-bar select').first()
    if (await dsSelect.count()) await dsSelect.selectOption(benchDs.id).catch(() => undefined)
    await shot(page, '01_dashboard_overview')
    for (const [label, name] of [
      ['So sánh Model', '02_dashboard_models'],
      ['Hiệu quả kỹ thuật', '03_dashboard_techniques'],
      ['Cấu hình kết hợp', '04_dashboard_combinations'],
      ['Tìm giải pháp tối ưu', '05_dashboard_optimizer'],
    ]) {
      await page.locator('.v3-tab', { hasText: label }).click()
      await shot(page, name)
    }

    // SCR-02.1 Experiments with a real 2-model session and verified reference (inline diff)
    await page.goto(`${FE_URL}/experiments${multiSession ? `?session=${multiSession.id}` : ''}`)
    await page.waitForSelector('.exp-transcript-grid')
    await shot(page, '06_experiments_live')

    // SCR-03 Datasets
    await page.goto(`${FE_URL}/datasets`)
    await page.waitForSelector('.ds-kpi')
    await shot(page, '07_datasets_list')

    // SCR-04.1 Dataset detail
    await page.goto(`${FE_URL}/datasets/${benchDs.id}`)
    await page.waitForSelector('.v3-tabs')
    await shot(page, '08_dataset_detail')

    // SCR-05.2 / 05.3 Benchmark wizard (3 models selected; nothing is started)
    await page.goto(`${FE_URL}/datasets/${benchDs.id}/benchmark`)
    await page.getByRole('button', { name: /Tiếp tục/ }).first().click()
    await page.waitForSelector('.bw-model-card')
    const cards = page.locator('.bw-model-card')
    for (const name of ['Gemini', 'PhoWhisper']) {
      const box = cards.filter({ hasText: name }).locator('input[type=checkbox]')
      if (!(await box.isChecked())) await box.check()
    }
    await cards.first().click()
    await shot(page, '09_benchmark_step2')
    await page.getByRole('button', { name: /Tiếp tục/ }).last().click()
    await page.waitForTimeout(1200)
    await shot(page, '10_benchmark_step3')

    // SCR-07.1 Models & techniques
    await page.goto(`${FE_URL}/models`)
    await page.waitForTimeout(600)
    await shot(page, '11_models_tech')
  })
})
