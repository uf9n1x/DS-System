/**
 * 把 vditor 的运行时资源复制到 public/assets/vditor。
 *
 * 为什么需要：Vditor 默认从 unpkg CDN 拉 lute.min.js、i18n、图标与 emoji，
 * 内网断网环境会直接白屏。复制到本地后用 cdn: '/assets/vditor' 指向静态目录。
 *
 * 为什么放在 public/assets 下：Vite 会把 public/ 内容复制到 dist/ 根目录，
 * 而后端只为 dist/assets/ 注册了静态路由；放在 public/vditor/ 会让生产环境的
 * .js 请求落到 SPA 回退，返回 index.html 导致白屏。
 */
import { cp, mkdir, rm } from 'node:fs/promises'
import { existsSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const source = resolve(root, 'node_modules/vditor/dist')
const target = resolve(root, 'public/assets/vditor/dist')

if (!existsSync(source)) {
  console.error('未找到 node_modules/vditor，请先执行 npm install')
  process.exit(1)
}

await rm(target, { recursive: true, force: true })
await mkdir(target, { recursive: true })
await cp(source, target, { recursive: true })
console.log('vditor 资源已复制到 public/assets/vditor/dist')
