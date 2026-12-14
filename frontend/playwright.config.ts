import { defineConfig } from '@playwright/test'
import path from 'node:path'

// E2E runs against the REAL backend (http://127.0.0.1:8000) and REAL models through the Vite dev
// server. Start both first (see docs/DEVELOPMENT_GUIDE.md). The microphone is Chromium's fake capture device
// fed with a Vietnamese VIVOS clip (e2e/fixtures/fake_mic_48k.wav, 48 kHz stereo).
const fakeMic = path.resolve('e2e/fixtures/fake_mic_48k.wav')

export default defineConfig({
  testDir: 'e2e',
  timeout: 240_000,
  expect: { timeout: 30_000 },
  workers: 1,
  reporter: [['list'], ['html', { open: 'never' }]],
  use: {
    baseURL: process.env.E2E_BASE_URL || 'http://localhost:5173',
    permissions: ['microphone'],
    launchOptions: {
      args: ['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', `--use-file-for-fake-audio-capture=${fakeMic}`],
    },
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
})
