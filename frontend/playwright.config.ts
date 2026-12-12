import { defineConfig, devices } from '@playwright/test'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

// E2E runs against a real backend with a throwaway SQLite file seeded from data/*.csv,
// the clock pinned to the dataset snapshot, and the offline mock LLM provider.
// Not in-memory: that shares one connection across request threads, which SQLite rejects under concurrency.
const backendDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../backend')
const python =
  process.env.E2E_PYTHON ??
  path.join(backendDir, '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python')
if (!fs.existsSync(python)) {
  throw new Error(
    `E2E needs the backend virtualenv Python at ${python}. Create it (see README quick start) or set E2E_PYTHON.`,
  )
}
const API_PORT = Number(process.env.E2E_API_PORT ?? 8011)
const WEB_PORT = Number(process.env.E2E_WEB_PORT ?? 5174)
// Explicit IPv4 everywhere: "localhost" can resolve to ::1 while a server listens on 127.0.0.1.
const HOST = '127.0.0.1'
const e2eDb = path.join(os.tmpdir(), `daily-brew-e2e-${API_PORT}.db`).replaceAll('\\', '/')
// This file belongs to the E2E run only: start every run from a freshly migrated, seeded database.
// Workers load this config too, while the server is running; only the main process may delete it.
if (!process.env.TEST_WORKER_INDEX) fs.rmSync(e2eDb, { force: true })
const channel = process.env.E2E_BROWSER_CHANNEL ?? 'chrome'

export default defineConfig({
  testDir: './e2e',
  fullyParallel: false,
  retries: 0,
  reporter: [['list']],
  use: {
    baseURL: `http://${HOST}:${WEB_PORT}`,
    trace: 'retain-on-failure',
  },
  projects: [{ name: 'desktop', use: { ...devices['Desktop Chrome'], channel } }],
  webServer: [
    {
      command: `"${python}" -m uvicorn app.main:app --host ${HOST} --port ${API_PORT}`,
      cwd: backendDir,
      url: `http://${HOST}:${API_PORT}/api/health/live`,
      reuseExistingServer: false,
      timeout: 60_000,
      stdout: 'pipe',
      stderr: 'pipe',
      env: {
        APP_ENV: 'demo',
        DATABASE_URL: `sqlite:///${e2eDb}`,
        AS_OF_DATE: '2026-11-27T18:00:00',
        LLM_PROVIDER: 'mock',
        AUTO_SEED: 'true',
        LOG_LEVEL: 'WARNING',
        CORS_ORIGINS: `["http://${HOST}:${WEB_PORT}"]`,
      },
    },
    {
      command: `npx vite --host ${HOST} --port ${WEB_PORT} --strictPort`,
      url: `http://${HOST}:${WEB_PORT}`,
      reuseExistingServer: false,
      timeout: 60_000,
      stdout: 'pipe',
      env: { VITE_API_PROXY_TARGET: `http://${HOST}:${API_PORT}` },
    },
  ],
})
