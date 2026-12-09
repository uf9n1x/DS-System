import { mkdirSync } from 'node:fs'
import { resolve } from 'node:path'

import { expect, test } from '@playwright/test'

const ADMIN_PASSWORD = process.env.DS_ADMIN_PASSWORD
const PASSWORD_AFTER_RESET = 'E2eNew12345ab'
const SCREENSHOT_DIR = resolve(
  import.meta.dirname,
  '..',
  'test-results',
  'phase19-task6',
)

test.skip(!ADMIN_PASSWORD, '需要设置 DS_ADMIN_PASSWORD 才能运行 E2E')
test.use({ viewport: { width: 1440, height: 900 } })

/**
 * 生成带时间戳与随机片段的唯一后缀，避免同一轮 E2E 内重名。
 *
 * @returns {string} 仅包含小写字母、数字与下划线的后缀
 */
function uniqueSuffix() {
  return `${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 6)}`
}

/**
 * 页面登录并等待跳转完成。
 *
 * @param {import('@playwright/test').Page} page Playwright 页面
 * @param {string} username 用户名
 * @param {string} password 密码
 * @param {(url: URL) => boolean} [expected] 期望落点的 URL 判定
 * @returns {Promise<void>}
 */
async function login(page, username, password, expected) {
  await page.goto('/login')
  await page.getByLabel('用户名').fill(username)
  await page.getByLabel('密码').fill(password)
  await page.getByRole('button', { name: '登录' }).click()
  await page.waitForURL(expected || ((url) => url.pathname === '/category/root'))
}

/**
 * 读取页面 localStorage 中的 JWT，用于测试侧的只读 API 校验。
 *
 * @param {import('@playwright/test').Page} page Playwright 页面
 * @returns {Promise<{Authorization: string}>} 可直接传给 request 的请求头
 */
async function pageAuthHeaders(page) {
  const token = await page.evaluate(() => localStorage.getItem('token'))
  expect(token, '页面应已保存登录令牌').toBeTruthy()
  return { Authorization: `Bearer ${token}` }
}

/**
 * 用管理员账号登录 API 并返回鉴权请求头。
 *
 * 注意：系统为 JWT 单点登录，随后若在页面上再次登录同一管理员，
 * 这里的 token 会失效；需要页面登录后的校验请改用 pageAuthHeaders。
 *
 * @param {import('@playwright/test').APIRequestContext} request API 请求上下文
 * @returns {Promise<{Authorization: string}>} 请求头
 */
async function adminApiHeaders(request) {
  const response = await request.post('/api/auth/login', {
    data: { username: 'admin', password: ADMIN_PASSWORD },
  })
  const body = await response.text()
  expect(response.ok(), body).toBeTruthy()
  return { Authorization: `Bearer ${JSON.parse(body).access_token}` }
}

/**
 * 创建分类与资料表。
 *
 * @param {import('@playwright/test').APIRequestContext} request API 请求上下文
 * @param {{Authorization: string}} headers 管理员鉴权头
 * @param {object} options 建表参数
 * @param {string} options.categoryName 分类名
 * @param {string} options.tableName 表显示名
 * @param {Array<object>} options.fields 字段定义
 * @returns {Promise<{tableId: number, tableName: string, fields: Array<object>}>} 表信息
 */
async function createTable(request, headers, { categoryName, tableName, fields }) {
  const category = await request.post('/api/nodes', {
    headers,
    data: { parent_id: null, node_type: 'category', name: categoryName },
  })
  const categoryBody = await category.text()
  expect(category.ok(), categoryBody).toBeTruthy()
  const categoryId = JSON.parse(categoryBody).node.id

  const table = await request.post('/api/tables', {
    headers,
    data: { parent_id: categoryId, display_name: tableName, fields },
  })
  const tableBody = await table.text()
  expect(table.ok(), tableBody).toBeTruthy()
  const payload = JSON.parse(tableBody)
  return { tableId: payload.table.id, tableName, fields: payload.table.fields }
}

/**
 * 创建一行并返回行 id。
 *
 * @param {import('@playwright/test').APIRequestContext} request API 请求上下文
 * @param {{Authorization: string}} headers 管理员鉴权头
 * @param {number} tableId 表 id
 * @param {object} values 字段值
 * @returns {Promise<number>} 行 id
 */
async function createRow(request, headers, tableId, values) {
  const response = await request.post(`/api/tables/${tableId}/rows`, {
    headers,
    data: { values },
  })
  const body = await response.text()
  expect(response.ok(), body).toBeTruthy()
  return JSON.parse(body).row.id
}

/**
 * 上传一个文本附件；fieldId 缺省时落到默认附件槽位。
 *
 * @param {import('@playwright/test').APIRequestContext} request API 请求上下文
 * @param {{Authorization: string}} headers 管理员鉴权头
 * @param {number} tableId 表 id
 * @param {number} rowId 行 id
 * @param {string} filename 文件名
 * @param {number} [fieldId] 附件字段 id
 * @returns {Promise<void>}
 */
async function uploadAttachment(request, headers, tableId, rowId, filename, fieldId) {
  const response = await request.post(
    `/api/tables/${tableId}/rows/${rowId}/attachments`,
    {
      headers,
      multipart: {
        ...(fieldId ? { field_id: String(fieldId) } : {}),
        file: {
          name: filename,
          mimeType: 'text/plain',
          buffer: Buffer.from(`E2E 附件 ${filename}`, 'utf-8'),
        },
      },
    },
  )
  const body = await response.text()
  expect(response.ok(), body).toBeTruthy()
}

/**
 * 阅读个人资料卡中的某一项。
 *
 * @param {import('@playwright/test').Page} page Playwright 页面
 * @param {string} label 资料项名称
 * @returns {import('@playwright/test').Locator} 值节点
 */
function profileFact(page, label) {
  return page.locator('.profile-fact', { hasText: label }).locator('dd')
}

test.describe('阶段十九 个人页与批量操作', () => {
  test('个人设置展示、邮箱校验与改密取消', async ({ page, request }) => {
    await login(page, 'admin', ADMIN_PASSWORD)
    const headers = await pageAuthHeaders(page)

    const me = await request.get('/api/auth/me', { headers })
    const meBody = await me.text()
    expect(me.ok(), meBody).toBeTruthy()
    const originalEmail = JSON.parse(meBody).user.email

    try {
      await page.goto('/profile')
      await expect(page.getByRole('heading', { name: '个人设置' })).toBeVisible()
      await expect(profileFact(page, '用户名')).toHaveText('admin')
      await expect(profileFact(page, '角色')).toHaveText('管理员')
      await expect(profileFact(page, '状态')).toHaveText('正常')
      await expect(profileFact(page, '注册时间')).not.toHaveText('—')

      const emailInput = page.locator('#profile-email')
      await emailInput.fill('a@b')
      await page.locator('[data-test="save-email"]').click()
      await expect(page.locator('.profile-email__error')).toContainText('邮箱格式不正确')

      const suffix = uniqueSuffix()
      const nextEmail = `e2e_${suffix}@example.com`
      await emailInput.fill(nextEmail)
      await page.locator('[data-test="save-email"]').click()
      await expect(page.locator('.toast__message').filter({ hasText: '邮箱已保存' }))
        .toBeVisible()
      await expect(emailInput).toHaveValue(nextEmail)

      await page.locator('#old-password').fill('OldPass1234')
      await page.locator('#new-password').fill('NewPass1234')
      await page.locator('#confirm-password').fill('NewPass1234')
      await page.locator('#password').getByRole('button', { name: '取消' }).click()

      await expect(page.locator('#old-password')).toHaveValue('')
      await expect(page.locator('#new-password')).toHaveValue('')
      await expect(page.locator('#confirm-password')).toHaveValue('')
      expect(new URL(page.url()).pathname).toBe('/profile')
      expect(await page.evaluate(() => localStorage.getItem('token'))).toBeTruthy()
    } finally {
      // 恢复管理员邮箱，避免污染后续用例与人工验收
      const restored = await request.patch('/api/auth/me', {
        headers,
        data: { email: originalEmail ?? '' },
      })
      expect(restored.ok(), await restored.text()).toBeTruthy()
    }
  })

  test('强制改密用户落在个人页并可在改密后解除限制', async ({ page, request }) => {
    const suffix = uniqueSuffix()
    const username = `e2e_pwd_${suffix}`
    const headers = await adminApiHeaders(request)

    const created = await request.post('/api/admin/users', {
      headers,
      data: { username, password: PASSWORD_AFTER_RESET, role: 'user' },
    })
    const createdBody = await created.text()
    expect(created.ok(), createdBody).toBeTruthy()
    const userId = JSON.parse(createdBody).user.id

    const reset = await request.put(`/api/admin/users/${userId}`, {
      headers,
      data: { reset_password: true },
    })
    const resetBody = await reset.text()
    expect(reset.ok(), resetBody).toBeTruthy()
    const temporaryPassword = JSON.parse(resetBody).temporary_password
    expect(temporaryPassword).toBeTruthy()

    await login(
      page,
      username,
      temporaryPassword,
      (url) => url.pathname === '/profile' && url.hash === '#password',
    )

    await expect(page.locator('header.topbar')).toBeVisible()
    await expect(page.locator('#password')).toContainText('修改密码')
    await expect(page.locator('#old-password')).toBeFocused()

    await page.locator('#old-password').fill(temporaryPassword)
    await page.locator('#new-password').fill(PASSWORD_AFTER_RESET)
    await page.locator('#confirm-password').fill(PASSWORD_AFTER_RESET)
    await page.locator('#password').getByRole('button', { name: '保存' }).click()
    await page.waitForURL((url) => url.pathname === '/login')

    await login(page, username, PASSWORD_AFTER_RESET)
    await expect(page).toHaveURL(/\/category\/root$/)
  })

  test('批量删除当前页 2 行并清理 3 个附件', async ({ page, request }) => {
    const suffix = uniqueSuffix()
    const headers = await adminApiHeaders(request)
    const { tableId, tableName, fields } = await createTable(request, headers, {
      categoryName: `E2E批量根-${suffix}`,
      tableName: `E2E批量表-${suffix}`,
      fields: [
        { display_name: '姓名', field_type: 'text' },
        { display_name: '材料', field_type: 'attachment' },
      ],
    })
    const attachmentField = fields.find((field) => field.field_type === 'attachment')
    expect(attachmentField).toBeTruthy()

    const row1 = await createRow(request, headers, tableId, { f_1: 'E2E批量行一' })
    const row2 = await createRow(request, headers, tableId, { f_1: 'E2E批量行二' })
    await createRow(request, headers, tableId, { f_1: 'E2E批量行三' })

    await uploadAttachment(request, headers, tableId, row1, 'E2E批量附件1.txt')
    await uploadAttachment(
      request, headers, tableId, row1, 'E2E批量附件2.txt', attachmentField.id,
    )
    await uploadAttachment(
      request, headers, tableId, row2, 'E2E批量附件3.txt', attachmentField.id,
    )

    await login(page, 'admin', ADMIN_PASSWORD)
    const pageHeaders = await pageAuthHeaders(page)
    await page.goto(`/table/${tableId}`)
    await expect(page.getByRole('heading', { name: tableName })).toBeVisible()
    await expect(page.locator('tbody tr')).toHaveCount(3)

    await page.getByLabel('选择第 1 行').check()
    await page.getByLabel('选择第 2 行').check()
    await expect(page.locator('[data-test="selection-count"]')).toHaveText('已选 2 行')

    await page.locator('[data-test="selection-delete"]').click()
    const dialog = page.getByRole('dialog', { name: '批量删除' })
    await expect(dialog).toContainText(
      '删除后不可恢复，选中的 2 行共 3 个附件也会一并删除，如有需要，请先下载保存',
    )
    await dialog.getByRole('button', { name: '删除' }).click()

    const toast = page.locator('.toast__message').filter({ hasText: '已删除 2 行' })
    await expect(toast).toBeVisible()
    await expect(toast).toContainText('清理 3 个附件')
    await expect(page.locator('tbody tr')).toHaveCount(1)
    await expect(page.locator('[data-test="selection-bar"]')).toHaveCount(0)

    const rows = await request.get(`/api/tables/${tableId}/rows`, { headers: pageHeaders })
    const rowsBody = await rows.text()
    expect(rows.ok(), rowsBody).toBeTruthy()
    expect(JSON.parse(rowsBody).total).toBe(1)

    for (const rowId of [row1, row2]) {
      const attachments = await request.get(
        `/api/tables/${tableId}/rows/${rowId}/attachments`,
        { headers: pageHeaders },
      )
      const attachmentsBody = await attachments.text()
      expect(attachments.ok(), attachmentsBody).toBeTruthy()
      const payload = JSON.parse(attachmentsBody).attachments
      expect(Object.values(payload).flat()).toHaveLength(0)
    }
  })

  test('选中 2 行导出 xlsx 与含附件 ZIP', async ({ page, request }) => {
    const suffix = uniqueSuffix()
    const headers = await adminApiHeaders(request)
    const { tableId, tableName, fields } = await createTable(request, headers, {
      categoryName: `E2E导出根-${suffix}`,
      tableName: `E2E选中导出表-${suffix}`,
      fields: [
        { display_name: '姓名', field_type: 'text' },
        { display_name: '材料', field_type: 'attachment' },
      ],
    })
    const attachmentField = fields.find((field) => field.field_type === 'attachment')
    expect(attachmentField).toBeTruthy()

    const row1 = await createRow(request, headers, tableId, { f_1: 'E2E导出行一' })
    const row2 = await createRow(request, headers, tableId, { f_1: 'E2E导出行二' })
    await createRow(request, headers, tableId, { f_1: 'E2E导出行三' })
    await uploadAttachment(
      request, headers, tableId, row1, 'E2E导出附件1.txt', attachmentField.id,
    )
    await uploadAttachment(
      request, headers, tableId, row2, 'E2E导出附件2.txt', attachmentField.id,
    )

    await login(page, 'admin', ADMIN_PASSWORD)
    const pageHeaders = await pageAuthHeaders(page)
    await page.goto(`/table/${tableId}`)
    await expect(page.getByRole('heading', { name: tableName })).toBeVisible()
    await page.getByLabel('选择第 1 行').check()
    await page.getByLabel('选择第 2 行').check()

    const [xlsx] = await Promise.all([
      page.waitForEvent('download'),
      page.getByRole('button', { name: '导出', exact: true }).click(),
    ])
    expect(xlsx.suggestedFilename()).toMatch(/\.xlsx$/)

    const xlsxApi = await request.get(
      `/api/tables/${tableId}/export?format=xlsx&ids=${row1},${row2}`,
      { headers: pageHeaders },
    )
    expect(xlsxApi.status(), await xlsxApi.text()).toBe(200)
    expect(xlsxApi.headers()['x-export-rows']).toBe('2')

    await page.getByRole('button', { name: '更多' }).click()
    const [zip] = await Promise.all([
      page.waitForEvent('download'),
      page.getByRole('menuitem', { name: '导出含附件（ZIP）' }).click(),
    ])
    expect(zip.suggestedFilename()).toMatch(/\.zip$/)

    const zipApi = await request.get(
      `/api/tables/${tableId}/export?format=xlsx&include_attachments=true&ids=${row1},${row2}`,
      { headers: pageHeaders },
    )
    expect(zipApi.status(), await zipApi.text()).toBe(200)
    expect(zipApi.headers()['x-export-rows']).toBe('2')
    expect(zipApi.headers()['content-type']).toContain('zip')
  })

  test('个人页与选中表格 1440/768/375 视觉核对', async ({ page, request }) => {
    mkdirSync(SCREENSHOT_DIR, { recursive: true })

    const suffix = uniqueSuffix()
    const headers = await adminApiHeaders(request)
    const visualFields = Array.from({ length: 9 }, (_, index) => ({
      display_name: `E2E字段${index + 1}`,
      field_type: 'text',
    }))
    visualFields.push({ display_name: 'E2E材料', field_type: 'attachment' })

    const { tableId, tableName } = await createTable(request, headers, {
      categoryName: `E2E视觉根-${suffix}`,
      tableName: `E2E视觉表-${suffix}`,
      fields: visualFields,
    })
    const longValue = `E2E视觉行-${suffix}-项目编号-备注说明文本`
    const values = Object.fromEntries(
      visualFields
        .filter((field) => field.field_type === 'text')
        .map((field, index) => [`f_${index + 1}`, `${longValue}-${index + 1}`]),
    )
    await createRow(request, headers, tableId, values)
    await createRow(request, headers, tableId, values)
    await createRow(request, headers, tableId, values)

    await login(page, 'admin', ADMIN_PASSWORD)
    await page.goto('/profile')
    await expect(page.getByRole('heading', { name: '个人设置' })).toBeVisible()

    for (const [width, height] of [[1440, 900], [768, 900], [375, 812]]) {
      await page.setViewportSize({ width, height })
      await page.waitForTimeout(150)
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth - window.innerWidth,
      )
      expect(overflow, `个人页 ${width} 档不应横向溢出`).toBeLessThanOrEqual(1)
      await page.screenshot({
        path: resolve(SCREENSHOT_DIR, `profile-${width}.png`),
        fullPage: true,
      })
    }

    await page.setViewportSize({ width: 1440, height: 900 })
    await page.goto(`/table/${tableId}`)
    await expect(page.getByRole('heading', { name: tableName })).toBeVisible()
    await page.getByLabel('选择第 1 行').check()
    await page.getByLabel('选择第 2 行').check()
    await expect(page.locator('[data-test="selection-count"]')).toHaveText('已选 2 行')

    for (const [width, height] of [[1440, 900], [768, 900], [375, 812]]) {
      await page.setViewportSize({ width, height })
      await page.locator('.data-table__scroll').evaluate((node) => {
        node.scrollLeft = 0
      })
      await page.waitForTimeout(150)

      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth - window.innerWidth,
      )
      expect(overflow, `表格页 ${width} 档不应横向溢出`).toBeLessThanOrEqual(1)

      if (width === 375) {
        const bar = page.locator('[data-test="selection-bar"]')
        const box = await bar.boundingBox()
        expect(box).toBeTruthy()
        expect(box.x).toBeGreaterThanOrEqual(-1)
        expect(box.x + box.width).toBeLessThanOrEqual(376)
        expect(box.height).toBeGreaterThan(80)
        await expect(bar).toHaveCSS('flex-wrap', 'wrap')
        const layout = await bar.evaluate((node) => {
          const rect = node.getBoundingClientRect()
          return {
            height: rect.height,
            children: Array.from(node.children).map((child) => {
              const childRect = child.getBoundingClientRect()
              return {
                text: child.textContent.trim(),
                left: childRect.left - rect.left,
                right: childRect.right - rect.left,
              }
            }),
          }
        })
        for (const child of layout.children) {
          expect(child.left).toBeGreaterThanOrEqual(-1)
          expect(child.right).toBeLessThanOrEqual(box.width + 1)
        }
      }

      await page.screenshot({
        path: resolve(SCREENSHOT_DIR, `table-selection-${width}.png`),
        fullPage: true,
      })

      const metrics = await page.locator('.data-table__scroll').evaluate((container) => {
        container.scrollLeft = container.scrollWidth
        const rect = container.getBoundingClientRect()
        const checkbox = container.querySelector('tbody tr td.data-table__sticky-left')
        const action = container.querySelector('tbody tr td.data-table__sticky-right')
        return {
          horizontalOverflow: container.scrollWidth - container.clientWidth,
          checkboxLeftOffset: checkbox
            ? checkbox.getBoundingClientRect().left - rect.left
            : null,
          checkboxWidth: checkbox ? checkbox.getBoundingClientRect().width : null,
          actionRightOffset: action
            ? rect.right - action.getBoundingClientRect().right
            : null,
          actionWidth: action ? action.getBoundingClientRect().width : null,
        }
      })
      expect(metrics.horizontalOverflow, `${width} 档应存在横向滚动`).toBeGreaterThan(0)
      expect(Math.abs(metrics.checkboxLeftOffset), '复选框列应保持贴左')
        .toBeLessThanOrEqual(1)
      expect(Math.abs(metrics.actionRightOffset), '操作列应保持贴右')
        .toBeLessThanOrEqual(1)
      expect(metrics.checkboxWidth, '复选框列宽度应固定为 44px').toBeLessThanOrEqual(45)
      expect(metrics.actionWidth, '操作列不应被挤压').toBeGreaterThanOrEqual(80)

      const selectedActionBackground = await page
        .locator('tbody tr.is-selected td.data-table__sticky-right')
        .first()
        .evaluate((node) => {
          const style = getComputedStyle(node)
          return {
            backgroundColor: style.backgroundColor,
            backgroundImage: style.backgroundImage,
          }
        })
      expect(selectedActionBackground.backgroundImage).not.toBe('none')
      expect(selectedActionBackground.backgroundColor).toMatch(/^rgb\(/)
    }
  })
})
