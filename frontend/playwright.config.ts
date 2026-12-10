import { defineConfig, devices } from '@playwright/test'
import os from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

// E2E runs against a real backend with a throwaway SQLite file seeded from data/*.csv,
// the clock pinned to the dataset snapshot, and the offline mock LLM provider.
// Not in-memory: that shares one connection across request threads, which SQLite rejects under concurrency.
const backendDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../backend')
const e2eDb = path.join(os.tmpdir(), 'daily-brew-e2e.db').replaceAll('\\', '/')
const python =
  process.env.E2E_PYTHON ??
  path.join(backendDir, '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python')
const API_PORT = 8011
const WEB_PORT = 5174

export default defineConfig({
  testDir: './e2e',
  fullyParallel: false,
  retries: 0,
  reporter: [['list']],
  use: {
    baseURL: `http://localhost:${WEB_PORT}`,
    channel: process.env.E2E_BROWSER_CHANNEL ?? 'chrome',
    trace: 'retain-on-failure',
  },
  projects: [
    {
      name: 'desktop',
      use: { ...devices['Desktop Chrome'], channel: process.env.E2E_BROWSER_CHANNEL ?? 'chrome' },
    },
  ],
  webServer: [
    {
      command: `"${python}" -m uvicorn app.main:app --port ${API_PORT}`,
      cwd: backendDir,
      url: `http://127.0.0.1:${API_PORT}/api/health`,
      reuseExistingServer: false,
      env: {
        DATABASE_URL: `sqlite:///${e2eDb}`,
        AS_OF_DATE: '2026-11-27T18:00:00',
        LLM_PROVIDER: 'mock',
        AUTO_SEED: 'true',
        LOG_LEVEL: 'WARNING',
        CORS_ORIGINS: `["http://localhost:${WEB_PORT}"]`,
      },
    },
    {
      command: `npx vite --port ${WEB_PORT} --strictPort`,
      url: `http://localhost:${WEB_PORT}`,
      reuseExistingServer: false,
      env: { VITE_API_PROXY_TARGET: `http://127.0.0.1:${API_PORT}` },
    },
  ],
})
