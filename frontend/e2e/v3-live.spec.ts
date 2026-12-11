import { test, expect } from '@playwright/test'

// Real live-recording flow on the V3 Experiments screen: Chromium's fake microphone plays a Vietnamese
// VIVOS clip (playwright.config.ts), Parakeet transcribes it while recording, and on stop the live
// transcript is persisted as a 'live' session labelled "Streaming mô phỏng" (Parakeet is chunked).
// Run: E2E_FRONTEND_URL=http://localhost:5174 E2E_BACKEND_URL=http://127.0.0.1:8010 npx playwright test e2e/v3-live.spec.ts
const FE_URL = process.env.E2E_FRONTEND_URL || 'http://localhost:5174'
const BE_URL = process.env.E2E_BACKEND_URL || 'http://127.0.0.1:8010'
const SHOTS = '../artifacts/ui-verification'

test('live recording streams text, then persists the live result without re-running it', async ({ page, request }) => {
  const before = (await (await request.get(`${BE_URL}/api/v3/experiments`)).json()).items.length

  await page.goto(`${FE_URL}/experiments`)
  await page.waitForSelector('.exp-transcript-grid')
  // exactly one model: Parakeet RAW (default preselection is the first ready model)
  await expect(page.getByRole('button', { name: /Mô hình \(1\)/ })).toBeVisible()
  // selecting a model immediately creates its cell (before any recording)
  await expect(page.locator('.exp-card', { hasText: 'Chờ bắt đầu' })).toHaveCount(1)
  await page.screenshot({ path: `${SHOTS}/live_01_selected.png` })

  await page.getByRole('button', { name: /Bắt đầu ghi/ }).click()
  await page.waitForTimeout(1500)
  await page.screenshot({ path: `${SHOTS}/live_02_recording.png` })

  // text must appear WHILE recording; only recognised text counts (finals + grey partial), not placeholders
  const liveBody = page.locator('.exp-live-body').first()
  const recognised = async () => (await liveBody.locator('.exp-live-text, .exp-live-partial').allInnerTexts()).join(' ').trim()
  await expect(page.locator('.exp-card .v3-badge', { hasText: 'Streaming mô phỏng' }).first()).toBeVisible()
  await expect.poll(async () => (await recognised()).length, { timeout: 120_000 }).toBeGreaterThan(5)
  const liveText = await recognised()
  // mic activity meter moves with the real input level (bars taller than the 2px floor)
  const meter = page.locator('svg.lrb-wave')
  await expect(meter).toBeVisible()
  const maxBar = await meter.locator('rect').evaluateAll((els) => Math.max(...els.map((e) => Number(e.getAttribute('height')))))
  expect(maxBar).toBeGreaterThan(6)
  // live decibel reading next to the waveform (dBFS, with zone label and peak)
  const dbBox = page.locator('.lrb-db')
  await expect(dbBox).toBeVisible()
  const dbText = await dbBox.locator('.lrb-db-val').innerText()
  expect(Number(dbText.replace('−', '-'))).toBeLessThan(0)
  await expect(dbBox.locator('.lrb-db-zone')).toHaveText(/Im lặng|Nhỏ|Tốt|Quá lớn/)
  await expect(dbBox).toContainText('Đỉnh')
  await page.screenshot({ path: `${SHOTS}/live_03_streaming.png` })

  // pause / resume like Voice Memos
  await page.getByRole('button', { name: 'Tạm dừng' }).click()
  await expect(page.locator('.lrb-status')).toHaveText(/Tạm dừng/)
  await page.screenshot({ path: `${SHOTS}/live_04_paused.png` })
  await page.getByRole('button', { name: 'Tiếp tục ghi' }).click()
  await expect(page.locator('.lrb-status')).toHaveText(/Đang ghi|Không nghe thấy/)

  await page.getByRole('button', { name: /Dừng ghi âm/ }).click()
  await expect(page.getByText('Đã lưu kết quả ghi âm trực tiếp vào lịch sử thử nghiệm.')).toBeVisible({ timeout: 120_000 })

  const items = (await (await request.get(`${BE_URL}/api/v3/experiments`)).json()).items
  expect(items.length).toBe(before + 1)
  const sess = await (await request.get(`${BE_URL}/api/v3/experiments/${items[0].id}`)).json()
  expect(sess.mode).toBe('live')
  expect(sess.runs).toHaveLength(1)
  expect(sess.runs[0].status).toBe('success')
  expect(sess.runs[0].streaming_kind).toBe('chunked_streaming')
  expect((sess.runs[0].raw_text || '').length).toBeGreaterThan(5)
  // post-recording quality assessment: chip on the solutions bar -> panel in "Bản ghi âm chung"
  const chip = page.locator('.exp-aq-chip')
  await expect(chip).toBeVisible({ timeout: 30_000 })
  await expect(chip).toContainText(/Tốt|Chấp nhận được|Kém/)
  await chip.click()
  const panel = page.locator('.aq')
  await expect(panel).toBeVisible()
  await expect(panel.locator('.aq-tile')).toHaveCount(6)
  await expect(panel.locator('svg.aq-wave rect.aq-bar').first()).toBeVisible()
  await page.screenshot({ path: `${SHOTS}/live_05_quality.png`, fullPage: true })
  console.log(`live text shown: ${liveText.slice(0, 120)}`)
  console.log(`quality: ${await chip.innerText()}`)
  console.log(`persisted: ${sess.code} ${sess.runs[0].raw_text.slice(0, 120)}`)
})
