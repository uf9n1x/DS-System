/**
 * E2E 全局清理：所有 spec 跑完后统一清理测试数据。
 *
 * 为什么要全局而不是写在某个 spec 的 afterAll 里（2026-12-07 修）：
 * 原先清理钩子只挂在 smoke.spec.js 上，而 Playwright 的 afterAll 是
 * **按文件**执行的 —— smoke.spec.js 先跑完就清一次，之后
 * ui-regression.spec.js 又造了一批节点/文档，再没人清，
 * 于是 ds_system_e2e 残留 12 个节点 + 2 份上传文件。
 *
 * 放在 globalTeardown 里，无论跑几个 spec、顺序如何，收尾只执行一次。
 */
import { execFileSync } from 'node:child_process'
import { resolve } from 'node:path'

const REPO_ROOT = resolve(import.meta.dirname, '..', '..')
const PYTHON = resolve(REPO_ROOT, '.venv', 'Scripts', 'python.exe')

export default async function globalTeardown() {
  if (!process.env.DS_ADMIN_PASSWORD) {
    // 没有密码说明没真正跑后端用例，无需清理
    return
  }
  try {
    execFileSync(
      PYTHON,
      ['-m', 'backend.scripts.e2e_cleanup', '--apply'],
      { cwd: REPO_ROOT, stdio: 'pipe', env: { ...process.env } },
    )
  } catch (error) {
    // 清理失败不能让测试结果变成失败，但必须显式喊出来
    console.warn('[e2e] 清理失败：', error?.message || error)
  }
}
