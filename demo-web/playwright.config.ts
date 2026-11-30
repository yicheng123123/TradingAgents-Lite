import { defineConfig, devices } from '@playwright/test'

const local = 'http://127.0.0.1:4173/TradingAgents-Lite/'
export default defineConfig({
  testDir: './tests',
  testMatch: '*.spec.ts',
  fullyParallel: true,
  workers: 2,
  forbidOnly: !!process.env.CI,
  use: { ...devices['Desktop Chrome'], baseURL: process.env.DEMO_BASE_URL ?? local, trace: 'retain-on-failure' },
  webServer: process.env.DEMO_BASE_URL ? undefined : {
    command: 'npm run preview -- --host 127.0.0.1 --strictPort',
    url: local,
    reuseExistingServer: !process.env.CI,
  },
})
