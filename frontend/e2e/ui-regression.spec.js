/**
 * 前端可见性回归：用真实浏览器几何量断言，替换 jsdom 里恒真的假绿用例。
 *
 * 背景（阶段十一 P11-007）：`frontend/tests/phase11.spec.js` 里的
 * `expect(wrapper.find('.recycle__list').exists()).toBe(false)` 恒真
 * （选择器写错，且 jsdom 不算布局），390px 相关断言与 CSS 结论相反。
 * 本文件所有断言都是「真实渲染后量出来的」：
 * - 几何量：getBoundingClientRect / scrollHeight / clientHeight
 * - 焦点：document.activeElement
 * - 计算样式：getComputedStyle
 *
 * 每条用例都做过反向验证（改坏对应 CSS/模板 → 必红），记录见
 * docs/superpowers/plans/2026-12-06-ds-system-phase12-plan.md Task5。
 */
import { expect, test } from '@playwright/test'

const ADMIN_PASSWORD = process.env.DS_ADMIN_PASSWORD
const MOBILE = { width: 390, height: 844 }

test.skip(!ADMIN_PASSWORD, '需要设置 DS_ADMIN_PASSWORD 才能运行 E2E')

// 每条用例独立登录，避免依赖 smoke.spec.js 的 beforeAll 状态
async function login(page, username, password) {
  await page.goto('/login')
  await page.getByLabel('用户名').fill(username)
  await page.getByLabel('密码').fill(password)
  await page.getByRole('button', { name: '登录' }).click()
  await page.waitForURL(/\/(category\/root|change-password)/)
}

test.describe('390px 移动端布局', () => {
  test.use({ viewport: MOBILE })

  test('更多菜单按 ESC 关闭并把焦点还给触发按钮', async ({ page, request }) => {
    const suffix = Date.now().toString(36)
    const adminLogin = await request.post('/api/auth/login', {
      data: { username: 'admin', password: ADMIN_PASSWORD },
    })
    const headers = { Authorization: `Bearer ${(await adminLogin.json()).access_token}` }
    const created = await request.post('/api/nodes', {
      headers,
      data: { parent_id: null, node_type: 'category', name: `E2E菜单-${suffix}` },
    })
    expect(created.ok()).toBeTruthy()
    const nodeId = (await created.json()).node.id

    await login(page, 'admin', ADMIN_PASSWORD)
    await page.goto(`/category/${nodeId}`)
    const moreButton = page.getByRole('button', { name: '更多' }).first()
    await expect(moreButton).toBeVisible()

    await moreButton.click()
    const menu = page.locator('[role="menu"]')
    await expect(menu).toBeVisible()

    await page.keyboard.press('Escape')
    await expect(menu).toHaveCount(0)

    // 焦点必须回到“更多”按钮，而不是掉到 body 上
    const focusText = await page.evaluate(() => document.activeElement?.textContent || '')
    expect(focusText).toContain('更多')
  })

  test('回收站操作按钮在 390px 下保持单行且顶端对齐', async ({ page, request }) => {
    const suffix = Date.now().toString(36)
    const admin = await request.post('/api/auth/login', {
      data: { username: 'admin', password: ADMIN_PASSWORD },
    })
    const headers = { Authorization: `Bearer ${(await admin.json()).access_token}` }
    const created = await request.post('/api/nodes', {
      headers,
      data: { parent_id: null, node_type: 'category', name: `E2E回收-${suffix}` },
    })
    expect(created.ok()).toBeTruthy()
    const nodeId = (await created.json()).node.id
    const removed = await request.delete(`/api/nodes/${nodeId}`, { headers })
    expect(removed.ok()).toBeTruthy()

    await login(page, 'admin', ADMIN_PASSWORD)
    await page.goto('/recycle-bin')
    const card = page.locator('.batch-card').first()
    await expect(card).toBeVisible()

    // 两个按钮必须同一行（顶端一致）且不换行（scrollHeight 不超 clientHeight）
    const geometry = await card.evaluate((element) => {
      const buttons = [...element.querySelectorAll('.batch-card__actions button')]
      const rects = buttons.map((item) => item.getBoundingClientRect())
      return {
        count: buttons.length,
        tops: rects.map((rect) => Math.round(rect.top)),
        overflow: buttons.map(
          (item) => item.scrollHeight - item.clientHeight,
        ),
        actionsOverflow: (() => {
          const actions = element.querySelector('.batch-card__actions')
          return actions.scrollHeight - actions.clientHeight
        })(),
      }
    })

    expect(geometry.count).toBe(2)
    expect(new Set(geometry.tops).size).toBe(1)
    expect(geometry.actionsOverflow).toBeLessThanOrEqual(1)
    for (const overflow of geometry.overflow) {
      expect(overflow).toBeLessThanOrEqual(1)
    }
  })

  test('用户行在 390px 下用户名与状态不重叠，角色按口径隐藏', async ({ page }) => {
    await login(page, 'admin', ADMIN_PASSWORD)
    await page.goto('/admin/users')
    const row = page.locator('.user-row').first()
    await expect(row).toBeVisible()

    const measured = await row.evaluate((element) => {
      const name = element.querySelector('.user-row__name').getBoundingClientRect()
      const status = element.querySelector('.status-pill').getBoundingClientRect()
      const role = element.querySelector('.user-row__role')
      const overlap = !(
        name.right <= status.left + 0.5 ||
        status.right <= name.left + 0.5 ||
        name.bottom <= status.top + 0.5 ||
        status.bottom <= name.top + 0.5
      )
      return {
        overlap,
        roleDisplay: getComputedStyle(role).display,
        nameWidth: name.width,
        statusWidth: status.width,
      }
    })

    expect(measured.overlap).toBe(false)
    expect(measured.nameWidth).toBeGreaterThan(0)
    expect(measured.statusWidth).toBeGreaterThan(0)
    // 口径定稿：窄屏隐藏“角色”列、以“状态”替代（见阶段十二 Task5 验收表）
    expect(measured.roleDisplay).toBe('none')
  })

  test('侧栏“+ 新建”入口仅管理员可见', async ({ page }) => {
    await login(page, 'admin', ADMIN_PASSWORD)
    const createButton = page.getByRole('button', { name: '+ 新建' })
    await expect(createButton).toBeVisible()

    // 普通用户视角：直接清掉本地 token 后重新登录会麻烦，这里用 API 造一个只读用户
    const suffix = Date.now().toString(36)
    const adminLogin = await page.request.post('/api/auth/login', {
      data: { username: 'admin', password: ADMIN_PASSWORD },
    })
    const headers = { Authorization: `Bearer ${(await adminLogin.json()).access_token}` }
    const password = '{{SECRET_9m4kd2xq}}'
    await page.request.post('/api/admin/users', {
      headers,
      data: { username: `e2eview${suffix}`, password, role: 'user' },
    })

    await page.evaluate(() => localStorage.clear())
    await login(page, `e2eview${suffix}`, password)
    await expect(page.getByRole('button', { name: '+ 新建' })).toHaveCount(0)
  })

  test('字段类型下拉：有损目标置灰，无损目标可选', async ({ page }) => {
    const suffix = Date.now().toString(36)
    const adminLogin = await page.request.post('/api/auth/login', {
      data: { username: 'admin', password: ADMIN_PASSWORD },
    })
    const headers = { Authorization: `Bearer ${(await adminLogin.json()).access_token}` }
    const parent = await page.request.post('/api/nodes', {
      headers,
      data: { parent_id: null, node_type: 'category', name: `E2E设计根-${suffix}` },
    })
    expect(parent.ok()).toBeTruthy()
    const parentId = (await parent.json()).node.id
    const table = await page.request.post('/api/tables', {
      headers,
      data: {
        parent_id: parentId,
        display_name: `E2E设计-${suffix}`,
        fields: [{ display_name: '数量', field_type: 'int' }],
      },
    })
    expect(table.ok()).toBeTruthy()
    const tableId = (await table.json()).table.id

    await login(page, 'admin', ADMIN_PASSWORD)
    await page.goto(`/table/${tableId}/design`)
    const select = page.locator('#field-type')
    await expect(select).toBeVisible()

    const options = await select.evaluate((element) => (
      [...element.options].map((option) => ({
        value: option.value,
        disabled: option.disabled,
        selected: option.selected,
      }))
    ))

    // 与后端 SAFE_TRANSITIONS 对齐：int → decimal / text 无损（可选），
    // int → date / bool / select 有损（必须 disabled）。
    const byValue = Object.fromEntries(options.map((item) => [item.value, item]))
    expect(byValue.decimal?.disabled).toBe(false)
    expect(byValue.text?.disabled).toBe(false)
    expect(byValue.date?.disabled).toBe(true)
    expect(byValue.bool?.disabled).toBe(true)
    expect(byValue.select?.disabled).toBe(true)
  })
})

test.describe('长文档滚动布局', () => {
  test.use({ viewport: { width: 1440, height: 900 } })

  test('长文滚动时侧栏与版本栏固定，阅读区内部滚动', async ({ page, request }) => {
    const suffix = Date.now().toString(36)
    const admin = await request.post('/api/auth/login', {
      data: { username: 'admin', password: ADMIN_PASSWORD },
    })
    const headers = { Authorization: `Bearer ${(await admin.json()).access_token}` }
    const parent = await request.post('/api/nodes', {
      headers,
      data: { parent_id: null, node_type: 'category', name: `E2E滚动-${suffix}` },
    })
    expect(parent.ok()).toBeTruthy()
    const parentId = (await parent.json()).node.id

    // 生成长 Markdown：必须超过一屏，才能验证内部滚动
    const lines = ['# E2E 长文滚动验证', '']
    for (let index = 1; index <= 160; index += 1) {
      lines.push(`## 第 ${index} 节`, '', `第 ${index} 节正文，用于撑高阅读区。`, '')
    }
    const created = await request.post('/api/documents', {
      headers,
      multipart: {
        parent_id: String(parentId),
        title: `E2E滚动长文-${suffix}`,
        file: {
          name: 'scroll.md',
          mimeType: 'text/markdown',
          buffer: Buffer.from(lines.join('\n'), 'utf8'),
        },
      },
    })
    expect(created.ok()).toBeTruthy()
    const documentId = (await created.json()).document.id

    await login(page, 'admin', ADMIN_PASSWORD)
    await page.goto(`/document/${documentId}`)
    await expect(page.locator('.reader__markdown')).toBeVisible()

    const before = await page.evaluate(() => {
      const box = (selector) => {
        const element = document.querySelector(selector)
        if (!element) return null
        const rect = element.getBoundingClientRect()
        return { top: Math.round(rect.top), height: Math.round(rect.height) }
      }
      const scroller = document.querySelector('.reader__text')
      return {
        windowScrollY: Math.round(window.scrollY),
        side: box('.side-tree'),
        timeline: box('.timeline'),
        scrollable: scroller.scrollHeight > scroller.clientHeight + 2,
      }
    })
    expect(before.scrollable).toBe(true)

    await page.evaluate(() => {
      const scroller = document.querySelector('.reader__text')
      scroller.scrollTop = scroller.scrollHeight
    })
    await page.waitForTimeout(300)

    const after = await page.evaluate(() => {
      const box = (selector) => {
        const element = document.querySelector(selector)
        const rect = element.getBoundingClientRect()
        return { top: Math.round(rect.top), height: Math.round(rect.height) }
      }
      const scroller = document.querySelector('.reader__text')
      return {
        windowScrollY: Math.round(window.scrollY),
        side: box('.side-tree'),
        timeline: box('.timeline'),
        scrollTop: Math.round(scroller.scrollTop),
      }
    })

    // 反向验证：去掉 .document 高度约束后这三条必然失败
    expect(after.windowScrollY).toBe(0)
    expect(after.scrollTop).toBeGreaterThan(0)
    expect(after.side.top).toBe(before.side.top)
    expect(after.side.height).toBe(before.side.height)
    expect(after.timeline.top).toBe(before.timeline.top)
  })
})

test.describe('文档图片与资料表交互', () => {
  test.use({ viewport: { width: 1440, height: 900 } })

  test('长图完整显示，下边缘不被容器裁切', async ({ page, request }) => {
    const { execFileSync } = await import('node:child_process')
    const { resolve } = await import('node:path')
    const repoRoot = process.cwd().endsWith('frontend')
      ? resolve(process.cwd(), '..')
      : process.cwd()
    const suffix = Date.now().toString(36)
    const admin = await request.post('/api/auth/login', {
      data: { username: 'admin', password: ADMIN_PASSWORD },
    })
    const headers = { Authorization: `Bearer ${(await admin.json()).access_token}` }
    const category = await request.post('/api/nodes', {
      headers,
      data: { parent_id: null, node_type: 'category', name: `E2E长图-${suffix}` },
    })
    expect(category.ok()).toBeTruthy()
    const categoryId = (await category.json()).node.id

    // 生成 600x1600 的竖图，超过一屏，验证不裁切且可内部滚动
    const script = [
      'import base64',
      'from io import BytesIO',
      'from PIL import Image, ImageDraw',
      'img = Image.new("RGB", (600, 1600), "#F4F0E8")',
      'draw = ImageDraw.Draw(img)',
      'draw.rectangle([0, 0, 599, 1599], outline="#1C1917", width=6)',
      'draw.rectangle([40, 40, 560, 200], fill="#9C3B2E")',
      'draw.text((40, 1560), "E2E LONG IMAGE", fill="#57504A")',
      'buf = BytesIO()',
      'img.save(buf, format="PNG")',
      'print(base64.b64encode(buf.getvalue()).decode())',
    ].join('\n')
    const encoded = execFileSync(
      resolve(repoRoot, '.venv', 'Scripts', 'python.exe'),
      ['-c', script],
      { cwd: repoRoot, maxBuffer: 20 * 1024 * 1024 },
    ).toString().trim()
    const imageBuffer = Buffer.from(encoded, 'base64')

    const created = await request.post('/api/documents', {
      headers,
      multipart: {
        parent_id: String(categoryId),
        title: `E2E长图-${suffix}`,
        file: { name: 'long.png', mimeType: 'image/png', buffer: imageBuffer },
      },
    })
    expect(created.ok()).toBeTruthy()
    const documentId = (await created.json()).document.id

    await login(page, 'admin', ADMIN_PASSWORD)
    await page.goto(`/document/${documentId}`)
    await expect(page.locator('.reader__media img')).toBeVisible()

    const geometry = await page.evaluate(() => {
      const image = document.querySelector('.reader__media img').getBoundingClientRect()
      const media = document.querySelector('.reader__media').getBoundingClientRect()
      return {
        imageBottom: Math.round(image.bottom),
        mediaBottom: Math.round(media.bottom),
        imageHeight: Math.round(image.height),
      }
    })
    expect(geometry.imageHeight).toBeGreaterThan(0)
    expect(geometry.imageBottom).toBeLessThanOrEqual(geometry.mediaBottom + 1)
  })

  test('库表可直接切换，分页常驻且支持 20/50/100/500', async ({ page, request }) => {
    const suffix = Date.now().toString(36)
    const admin = await request.post('/api/auth/login', {
      data: { username: 'admin', password: ADMIN_PASSWORD },
    })
    const headers = { Authorization: `Bearer ${(await admin.json()).access_token}` }
    const category = await request.post('/api/nodes', {
      headers,
      data: { parent_id: null, node_type: 'category', name: `E2E切表-${suffix}` },
    })
    expect(category.ok()).toBeTruthy()
    const categoryId = (await category.json()).node.id

    const createTable = async (name) => {
      const response = await request.post('/api/tables', {
        headers,
        data: {
          parent_id: categoryId,
          display_name: name,
          fields: [
            { display_name: '名称', field_type: 'text' },
            { display_name: '数量', field_type: 'int' },
          ],
        },
      })
      expect(response.ok()).toBeTruthy()
      return (await response.json()).table
    }

    const first = await createTable(`E2E表甲-${suffix}`)
    const second = await createTable(`E2E表乙-${suffix}`)
    for (let index = 1; index <= 25; index += 1) {
      const row = await request.post(`/api/tables/${second.id}/rows`, {
        headers,
        data: { values: { f_1: `行 ${index}`, f_2: index } },
      })
      expect(row.ok()).toBeTruthy()
    }

    await login(page, 'admin', ADMIN_PASSWORD)
    await page.goto(`/category/${categoryId}`)
    const ownCategory = page.getByRole('treeitem', { name: `E2E切表-${suffix} · 分类` })
    await expect(ownCategory).toBeVisible()
    await ownCategory.locator('button[aria-label="展开子分类"]').click()
    await page.getByRole('treeitem', { name: `E2E表甲-${suffix} · 资料表` }).click()
    await expect(page.locator('.table-view__title')).toHaveText(`E2E表甲-${suffix}`)

    // 侧栏直接切第二张表：修复前路由参数变化但组件不重新加载
    await page.getByRole('treeitem', { name: `E2E表乙-${suffix} · 资料表` }).click()
    await expect(page).toHaveURL(new RegExp(`/table/${second.id}`))
    await expect(page.locator('.table-view__title')).toHaveText(`E2E表乙-${suffix}`)

    const pager = page.locator('[data-test="table-pager"]')
    await expect(pager).toBeVisible()
    const options = await page.locator('[data-test="page-size"] option').allTextContents()
    expect(options).toEqual(['20', '50', '100', '500'])

    await page.locator('[data-test="page-size"]').selectOption('20')
    await expect(page.locator('.data-table tbody tr')).toHaveCount(20)
    await expect(page.locator('.table-view__page-num')).toHaveText('1 / 2')
  })

  test('搜索按表聚合行命中，并提示仅展示前 5 条', async ({ page, request }) => {
    const suffix = Date.now().toString(36)
    const admin = await request.post('/api/auth/login', {
      data: { username: 'admin', password: ADMIN_PASSWORD },
    })
    const headers = { Authorization: `Bearer ${(await admin.json()).access_token}` }
    const category = await request.post('/api/nodes', {
      headers,
      data: { parent_id: null, node_type: 'category', name: `E2E搜索-${suffix}` },
    })
    expect(category.ok()).toBeTruthy()
    const categoryId = (await category.json()).node.id

    const table = await request.post('/api/tables', {
      headers,
      data: {
        parent_id: categoryId,
        display_name: `E2E巡检表-${suffix}`,
        fields: [{ display_name: '巡检项', field_type: 'text' }],
      },
    })
    expect(table.ok()).toBeTruthy()
    const tableId = (await table.json()).table.id
    for (let index = 1; index <= 8; index += 1) {
      const row = await request.post(`/api/tables/${tableId}/rows`, {
        headers,
        data: { values: { f_1: `巡检项 ${index}` } },
      })
      expect(row.ok()).toBeTruthy()
    }

    await login(page, 'admin', ADMIN_PASSWORD)
    await page.goto(`/search?q=${encodeURIComponent('巡检')}`)

    const tableCard = page.locator('.search__result--table')
    await expect(tableCard).toHaveCount(1)
    await expect(tableCard).toContainText('命中 8 行')
    await expect(tableCard).toContainText('仅显示前 5 条，打开资料表查看全部')

    await tableCard.click()
    await expect(page).toHaveURL(new RegExp(`/table/${tableId}`))
  })
})

test.describe('导入模板', () => {
  test('下载模板后按表头导入成功（用户报 500 的回归）', async ({ page, request }) => {
    const suffix = Date.now().toString(36)
    const adminLogin = await request.post('/api/auth/login', {
      data: { username: 'admin', password: ADMIN_PASSWORD },
    })
    const headers = { Authorization: `Bearer ${(await adminLogin.json()).access_token}` }
    const parent = await request.post('/api/nodes', {
      headers,
      data: { parent_id: null, node_type: 'category', name: `E2E模板根-${suffix}` },
    })
    expect(parent.ok()).toBeTruthy()
    const parentId = (await parent.json()).node.id
    const table = await request.post('/api/tables', {
      headers,
      data: {
        parent_id: parentId,
        display_name: `E2E模板表-${suffix}`,
        fields: [
          { display_name: '姓名', field_type: 'text' },
          { display_name: '数量', field_type: 'int' },
        ],
      },
    })
    expect(table.ok()).toBeTruthy()
    const tableId = (await table.json()).table.id

    await login(page, 'admin', ADMIN_PASSWORD)
    await page.goto(`/table/${tableId}`)

    // 点击「更多」→「下载导入模板」，断言浏览器真的收到了文件
    await page.getByRole('button', { name: '更多' }).click()
    const downloadPromise = page.waitForEvent('download')
    await page.getByRole('menuitem', { name: '下载导入模板' }).click()
    const download = await downloadPromise
    expect(download.suggestedFilename()).toContain('导入模板')
    await expect(page.getByText('模板已下载，按表头填写后再导入')).toBeVisible()

    // 页面登录会轮换单点登录标识，之前的 API token 已失效 → 重新取一次
    const relogin = await request.post('/api/auth/login', {
      data: { username: 'admin', password: ADMIN_PASSWORD },
    })
    const freshHeaders = {
      Authorization: `Bearer ${(await relogin.json()).access_token}`,
    }

    // 用带示例行的模板直接导入，必须成功（证明模板与表头自洽）
    const template = await request.get(
      `/api/tables/${tableId}/template?format=xlsx&sample=1`,
      { headers: freshHeaders },
    )
    expect(template.status(), await template.text()).toBe(200)
    const imported = await request.post(`/api/tables/${tableId}/rows/import`, {
      headers: freshHeaders,
      multipart: {
        file: {
          name: 'template.xlsx',
          mimeType: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
          buffer: await template.body(),
        },
      },
    })
    expect(imported.status()).toBe(200)
    expect((await imported.json()).imported).toBe(1)
  })

  test('导入越界数字给出可读原因而不是服务器内部错误', async ({ request }) => {
    const suffix = Date.now().toString(36)
    const adminLogin = await request.post('/api/auth/login', {
      data: { username: 'admin', password: ADMIN_PASSWORD },
    })
    const headers = { Authorization: `Bearer ${(await adminLogin.json()).access_token}` }
    const parent = await request.post('/api/nodes', {
      headers,
      data: { parent_id: null, node_type: 'category', name: `E2E越界根-${suffix}` },
    })
    const parentId = (await parent.json()).node.id
    const table = await request.post('/api/tables', {
      headers,
      data: {
        parent_id: parentId,
        display_name: `E2E越界表-${suffix}`,
        fields: [{ display_name: '数量', field_type: 'int' }],
      },
    })
    const tableId = (await table.json()).table.id

    const response = await request.post(`/api/tables/${tableId}/rows/import`, {
      headers,
      multipart: {
        file: {
          name: 'overflow.csv',
          mimeType: 'text/csv',
          buffer: Buffer.from('数量\n99999999999999999999\n', 'utf-8'),
        },
      },
    })

    expect(response.status()).toBe(400)
    const body = await response.json()
    expect(body.error).not.toContain('服务器内部错误')
    expect(body.error).toContain('整数')
  })
})

test.describe('文档预览升级（B3）', () => {
  test('docx 渲染为 HTML 且脚本被剥离', async ({ page, request }) => {
    const { execFileSync } = await import('node:child_process')
    const { resolve } = await import('node:path')
    const repoRoot = process.cwd().endsWith('frontend')
      ? resolve(process.cwd(), '..')
      : process.cwd()
    // 用 python-docx 造一份真实 docx（含标题/段落/表格 + 一段恶意脚本文字）
    const script = `
import io, sys
from docx import Document
doc = Document()
doc.add_heading('B3 预览验证标题', level=1)
doc.add_paragraph('这是一段正文，用于验证 docx 转 HTML。')
table = doc.add_table(rows=1, cols=2)
table.rows[0].cells[0].text = '列一'
table.rows[0].cells[1].text = '列二'
doc.add_paragraph('<script>window.__pwned = true</script>')
buf = io.BytesIO()
doc.save(buf)
sys.stdout.buffer.write(buf.getvalue())
`
    const docxBuffer = execFileSync(
      resolve(repoRoot, '.venv', 'Scripts', 'python.exe'),
      ['-c', script],
      { cwd: repoRoot, maxBuffer: 10 * 1024 * 1024 },
    )

    const suffix = Date.now().toString(36)
    const admin = await request.post('/api/auth/login', {
      data: { username: 'admin', password: ADMIN_PASSWORD },
    })
    const headers = { Authorization: `Bearer ${(await admin.json()).access_token}` }
    const parent = await request.post('/api/nodes', {
      headers,
      data: { parent_id: null, node_type: 'category', name: `E2E文档根-${suffix}` },
    })
    expect(parent.ok()).toBeTruthy()
    const parentId = (await parent.json()).node.id
    const created = await request.post('/api/documents', {
      headers,
      multipart: {
        parent_id: String(parentId),
        title: `E2E-docx-${suffix}`,
        file: {
          name: 'sample.docx',
          mimeType: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
          buffer: docxBuffer,
        },
      },
    })
    expect(created.ok()).toBeTruthy()
    const documentId = (await created.json()).document.id

    await login(page, 'admin', ADMIN_PASSWORD)
    await page.goto(`/document/${documentId}`)

    const body = page.locator('.reader__docx-body')
    await expect(body).toBeVisible()
    await expect(body).toContainText('B3 预览验证标题')
    await expect(body.locator('table')).toHaveCount(1)
    // 净化断言：文档里的 <script> 不得变成真实脚本
    expect(await page.evaluate(() => window.__pwned)).toBeUndefined()
    await expect(body.locator('script')).toHaveCount(0)
  })

  test('pdf 渲染出 canvas 且只预览前 20 页', async ({ page, request }) => {
    const { execFileSync } = await import('node:child_process')
    const { resolve } = await import('node:path')
    const repoRoot = process.cwd().endsWith('frontend')
      ? resolve(process.cwd(), '..')
      : process.cwd()
    // 造 25 页 PDF，验证"只渲染前 20 页 + 提示"
    const script = `
import io, sys
from reportlab.pdfgen import canvas as pdfcanvas
buf = io.BytesIO()
c = pdfcanvas.Canvas(buf, pagesize=(595, 842))
for i in range(25):
    c.drawString(72, 780, f'B3 PDF page {i + 1}')
    c.showPage()
c.save()
sys.stdout.buffer.write(buf.getvalue())
`
    const pdfBuffer = execFileSync(
      resolve(repoRoot, '.venv', 'Scripts', 'python.exe'),
      ['-c', script],
      { cwd: repoRoot, maxBuffer: 20 * 1024 * 1024 },
    )

    const suffix = Date.now().toString(36)
    const admin = await request.post('/api/auth/login', {
      data: { username: 'admin', password: ADMIN_PASSWORD },
    })
    const headers = { Authorization: `Bearer ${(await admin.json()).access_token}` }
    const parent = await request.post('/api/nodes', {
      headers,
      data: { parent_id: null, node_type: 'category', name: `E2E-pdf根-${suffix}` },
    })
    const parentId = (await parent.json()).node.id
    const created = await request.post('/api/documents', {
      headers,
      multipart: {
        parent_id: String(parentId),
        title: `E2E-pdf-${suffix}`,
        file: {
          name: 'sample.pdf',
          mimeType: 'application/pdf',
          buffer: pdfBuffer,
        },
      },
    })
    expect(created.ok()).toBeTruthy()
    const documentId = (await created.json()).document.id

    await login(page, 'admin', ADMIN_PASSWORD)
    await page.goto(`/document/${documentId}`)

    const pages = page.locator('.reader__pdf-pages canvas.pdf-page')
    await expect(pages).toHaveCount(20, { timeout: 30000 })
    await expect(page.getByText(/仅预览前 20 页，共 25 页/)).toBeVisible()
  })
})

test.describe('Markdown 插图（阶段十七）', () => {
  test.use({ viewport: { width: 1440, height: 900 } })

  test('Markdown 编辑器可插入图片并在保存后仍显示', async ({ page, request }) => {
    // 页面登录会轮换单点 token，所有 API 造数必须在 login(page) 之前完成
    const suffix = Date.now().toString(36)
    const admin = await request.post('/api/auth/login', {
      data: { username: 'admin', password: ADMIN_PASSWORD },
    })
    expect(admin.ok()).toBeTruthy()
    const headers = {
      Authorization: `Bearer ${(await admin.json()).access_token}`,
    }

    const parent = await request.post('/api/nodes', {
      headers,
      data: {
        parent_id: null,
        node_type: 'category',
        name: `E2E图片根-${suffix}`,
      },
    })
    expect(parent.ok()).toBeTruthy()
    const parentId = (await parent.json()).node.id

    const created = await request.post('/api/documents', {
      headers,
      multipart: {
        parent_id: String(parentId),
        title: `E2E图片文档-${suffix}`,
        file: {
          name: 'img.md',
          mimeType: 'text/markdown',
          buffer: Buffer.from('# 图\n', 'utf-8'),
        },
      },
    })
    expect(created.ok()).toBeTruthy()
    const documentId = (await created.json()).document.id

    // 1x1 透明 PNG：体积最小，又能验证 naturalWidth > 0
    const png = Buffer.from(
      'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==',
      'base64',
    )
    const uploaded = await request.post(`/api/documents/${documentId}/images`, {
      headers,
      multipart: {
        file: { name: 'dot.png', mimeType: 'image/png', buffer: png },
      },
    })
    expect(uploaded.ok()).toBeTruthy()
    const imageUrl = (await uploaded.json()).image.url
    expect(imageUrl).toContain(`/api/documents/${documentId}/images/`)

    const saved = await request.put(`/api/documents/${documentId}/content`, {
      headers,
      data: { content: `# 图\n\n![点](${imageUrl})\n` },
    })
    expect(saved.ok()).toBeTruthy()

    await login(page, 'admin', ADMIN_PASSWORD)
    await page.goto(`/document/${documentId}`)

    const image = page.locator('.reader__markdown img').first()
    await expect(image).toBeVisible()
    await expect.poll(async () => (
      image.evaluate((node) => node.complete && node.naturalWidth)
    ), { timeout: 10000 }).toBeGreaterThan(0)
  })
})

test.describe('阶段十七可访问性几何（Task6 收口）', () => {
  test.use({ viewport: { width: 1440, height: 900 } })

  test('编辑/保存/下载与 Vditor 工具按钮满足 44px 与焦点环', async ({ page, request }) => {
    const suffix = Date.now().toString(36)
    const admin = await request.post('/api/auth/login', {
      data: { username: 'admin', password: ADMIN_PASSWORD },
    })
    expect(admin.ok()).toBeTruthy()
    const headers = {
      Authorization: `Bearer ${(await admin.json()).access_token}`,
    }
    const parent = await request.post('/api/nodes', {
      headers,
      data: { parent_id: null, node_type: 'category', name: `E2E验收根-${suffix}` },
    })
    expect(parent.ok()).toBeTruthy()
    const parentId = (await parent.json()).node.id

    const md = await request.post('/api/documents', {
      headers,
      multipart: {
        parent_id: String(parentId),
        title: `E2E验收文档-${suffix}`,
        file: {
          name: 'a11y.md',
          mimeType: 'text/markdown',
          buffer: Buffer.from('# 可访问性核对\n\n正文内容。\n', 'utf-8'),
        },
      },
    })
    expect(md.ok()).toBeTruthy()
    const markdownId = (await md.json()).document.id

    const xlsx = await request.post('/api/documents', {
      headers,
      multipart: {
        parent_id: String(parentId),
        title: `E2E验收附件-${suffix}`,
        file: {
          name: 'a11y.xlsx',
          mimeType: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
          buffer: Buffer.from('PK\u0003\u0004'),
        },
      },
    })
    expect(xlsx.ok()).toBeTruthy()
    const xlsxId = (await xlsx.json()).document.id

    await login(page, 'admin', ADMIN_PASSWORD)

    /**
     * 断言控件矩形宽高均不小于 44px。
     *
     * @param {import('@playwright/test').Locator} locator 目标控件
     * @param {string} label 日志标签
     * @returns {Promise<void>}
     */
    async function expectTargetSize(locator, label) {
      const box = await locator.boundingBox()
      expect(box, `${label} 应可见`).not.toBeNull()
      expect(box.width, `${label} 宽度`).toBeGreaterThanOrEqual(44)
      expect(box.height, `${label} 高度`).toBeGreaterThanOrEqual(44)
    }

    /**
     * 键盘聚焦后读取计算样式中的焦点环。
     *
     * @param {import('@playwright/test').Locator} locator 目标控件
     * @param {string} label 日志标签
     * @returns {Promise<void>}
     */
    async function expectFocusRing(locator, label) {
      await page.keyboard.press('Tab')
      await locator.focus()
      const outline = await locator.evaluate((element) => {
        const style = getComputedStyle(element)
        return {
          width: style.outlineWidth,
          offset: style.outlineOffset,
        }
      })
      expect(outline.width, `${label} outlineWidth`).toBe('2px')
      expect(outline.offset, `${label} outlineOffset`).toBe('2px')
    }

    await page.goto(`/document/${markdownId}`)
    const edit = page.locator('.reader__edit')
    await expect(edit).toBeVisible()
    await expectTargetSize(edit, '编辑按钮')
    await expectFocusRing(edit, '编辑按钮')

    await edit.click()
    const save = page.locator('.reader__save')
    await expect(save).toBeVisible()
    await expectTargetSize(save, '保存按钮')
    await expectFocusRing(save, '保存按钮')

    const tool = page.locator('.vditor-toolbar__item .vditor-tooltipped').first()
    await expect(tool).toBeVisible()
    await expectTargetSize(tool, 'Vditor 首个工具按钮')
    await expectFocusRing(tool, 'Vditor 首个工具按钮')

    await page.setViewportSize({ width: 375, height: 812 })
    await page.waitForTimeout(300)
    const mobile = await page.evaluate(() => ({
      scrollWidth: document.documentElement.scrollWidth,
      clientWidth: document.documentElement.clientWidth,
    }))
    expect(mobile.scrollWidth).toBeLessThanOrEqual(mobile.clientWidth + 1)
    await expectTargetSize(tool, '375 档 Vditor 首个工具按钮')

    await page.goto(`/document/${xlsxId}`)
    const download = page.locator('.reader__download')
    await expect(download).toBeVisible()
    await expectTargetSize(download, '下载按钮')
    await expectFocusRing(download, '下载按钮')
  })
})
