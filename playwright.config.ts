import { defineConfig } from '@playwright/test'

const windows = process.platform === 'win32'
const python = windows ? '.venv\\Scripts\\python.exe' : '.venv/bin/python'
const baseURL = 'http://127.0.0.1:8765'

export default defineConfig({
  testDir: 'e2e',
  timeout: 30000,
  expect: { timeout: 5000 },
  outputDir: '.test-output/playwright',
  workers: 1,
  use: {
    baseURL,
    channel: process.env.BROWSER_CHANNEL || (windows ? 'msedge' : 'chromium'),
    screenshot: 'only-on-failure',
    reducedMotion: 'reduce',
  },
  webServer: {
    command: python + ' -m uvicorn backend.main:app --host 127.0.0.1 --port 8765',
    url: baseURL,
    reuseExistingServer: true,
  },
})
