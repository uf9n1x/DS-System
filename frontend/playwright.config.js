import { defineConfig } from '@playwright/test'
import { resolve } from 'node:path'

// E2E 冒烟配置：自动拉起独立库后端与前端，测试串行执行
const E2E_PORT = Number(process.env.DS_E2E_PORT || 5174)
const E2E_API_PORT = Number(process.env.DS_E2E_API_PORT || 5002)
const BASE_URL = process.env.DS_BASE_URL || `http://127.0.0.1:${E2E_PORT}`
const REPO_ROOT = resolve(import.meta.dirname, '..')
const PYTHON = resolve(REPO_ROOT, '.venv', 'Scripts', 'python.exe')

export default defineConfig({
  testDir: './e2e',
  // 全局收尾：所有 spec 跑完后统一清理，避免按文件 afterAll 漏清
  globalTeardown: './e2e/global-teardown.js',
  fullyParallel: false,
  workers: 1,
  timeout: 30000,
  retries: 0,
  reporter: 'list',
  webServer: [
    {
      command: `"${PYTHON}" -m backend.scripts.run_e2e_server`,
      url: `http://127.0.0.1:${E2E_API_PORT}/api/auth/health`,
      cwd: REPO_ROOT,
      reuseExistingServer: false,
      timeout: 180000,
      env: {
        E2E_APP_PORT: String(E2E_API_PORT),
      },
    },
    {
      command: `npm run dev -- --port ${E2E_PORT}`,
      url: BASE_URL,
      reuseExistingServer: false,
      timeout: 120000,
      env: {
        DS_PORT: String(E2E_PORT),
        DS_API_TARGET: `http://127.0.0.1:${E2E_API_PORT}`,
      },
    },
  ],
  use: {
    baseURL: BASE_URL,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
})
