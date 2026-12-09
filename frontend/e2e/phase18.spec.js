import { expect, test } from '@playwright/test'

const ADMIN_PASSWORD = process.env.DS_ADMIN_PASSWORD
const READONLY_PASSWORD = '{{SECRET_9m4kd2xq}}'

test.skip(!ADMIN_PASSWORD, '需要设置 DS_ADMIN_PASSWORD 才能运行 E2E')

/**
 * 页面登录。
 *
 * @param {object} page Playwright page
 * @param {string} username 用户名
 * @param {string} password 密码
 * @returns {Promise<void>}
 */
async function login(page, username, password) {
  await page.goto('/login')
  await page.getByLabel('用户名').fill(username)
  await page.getByLabel('密码').fill(password)
  await page.getByRole('button', { name: '登录' }).click()
  await page.waitForURL(/\/(category\/root|change-password)/)
}

/**
 * 用管理员 API 造一张没有附件字段的表。
 *
 * @param {object} request Playwright request 上下文
 * @param {string} suffix 唯一后缀
 * @returns {Promise<{tableId: number, tableName: string, headers: object}>} 表信息
 */
async function createPlainTable(request, suffix) {
  const admin = await request.post('/api/auth/login', {
    data: { username: 'admin', password: ADMIN_PASSWORD },
  })
  expect(admin.ok()).toBeTruthy()
  const headers = {
    Authorization: `Bearer ${(await admin.json()).access_token}`,
  }
  const category = await request.post('/api/nodes', {
    headers,
    data: { parent_id: null, node_type: 'category', name: `E2E附件根-${suffix}` },
  })
  expect(category.ok()).toBeTruthy()
  const categoryId = (await category.json()).node.id
  const tableName = `E2E附件表-${suffix}`
  const table = await request.post('/api/tables', {
    headers,
    data: {
      parent_id: categoryId,
      display_name: tableName,
      fields: [{ display_name: '名称', field_type: 'text' }],
    },
  })
  expect(table.ok()).toBeTruthy()
  return { tableId: (await table.json()).table.id, tableName, headers }
}

/**
 * 用管理员 API 造一张带附件字段的表。
 *
 * @param {object} request Playwright request 上下文
 * @param {string} suffix 唯一后缀
 * @returns {Promise<{tableId: number, tableName: string, headers: object, fields: Array}>} 表信息
 */
async function createAttachmentTable(request, suffix) {
  const admin = await request.post('/api/auth/login', {
    data: { username: 'admin', password: ADMIN_PASSWORD },
  })
  expect(admin.ok()).toBeTruthy()
  const headers = {
    Authorization: `Bearer ${(await admin.json()).access_token}`,
  }
  const category = await request.post('/api/nodes', {
    headers,
    data: { parent_id: null, node_type: 'category', name: `E2E附件字段根-${suffix}` },
  })
  expect(category.ok()).toBeTruthy()
  const categoryId = (await category.json()).node.id
  const tableName = `E2E附件字段表-${suffix}`
  const table = await request.post('/api/tables', {
    headers,
    data: {
      parent_id: categoryId,
      display_name: tableName,
      fields: [
        { display_name: '名称', field_type: 'text' },
        { display_name: '资料', field_type: 'attachment' },
      ],
    },
  })
  expect(table.ok()).toBeTruthy()
  const payload = await table.json()
  return {
    tableId: payload.table.id,
    tableName,
    headers,
    fields: payload.table.fields,
  }
}

test.describe('阶段十八 附件入口', () => {
  test.use({ viewport: { width: 1440, height: 900 } })

  test('无附件字段也能在新增行保存后直接上传并回显', async ({ page, request }) => {
    const suffix = Date.now().toString(36)
    const { tableId, tableName } = await createPlainTable(request, suffix)

    await login(page, 'admin', ADMIN_PASSWORD)
    await page.goto(`/table/${tableId}`)
    await expect(page.getByRole('heading', { name: tableName })).toBeVisible()

    await page.getByRole('button', { name: '新增行' }).click()
    // 保存后抽屉标题会从“新增行”变成“编辑行”，用稳定容器定位
    const drawer = page.locator('.row-drawer')
    await expect(drawer).toContainText('保存后可添加附件')
    await expect(drawer.locator('input[type="file"]')).toHaveCount(0)

    await drawer.locator('[data-field="f_1"]').fill('E2E附件行')
    await drawer.getByRole('button', { name: '保存' }).click()

    // 保存后抽屉不关闭，附件区出现上传入口
    const uploadLabel = drawer.locator('.row-attachments__pick')
    await expect(uploadLabel).toBeVisible()
    await uploadLabel.locator('input[type="file"]').setInputFiles({
      name: '说明.txt',
      mimeType: 'text/plain',
      buffer: Buffer.from('附件内容', 'utf-8'),
    })
    await expect(drawer).toContainText('说明.txt')

    await drawer.getByRole('button', { name: '完成' }).click()
    const row = page.locator('tbody tr', { hasText: 'E2E附件行' })
    await expect(row).toContainText('1 个附件')

    // 重新打开行，附件仍在
    await row.locator('[data-action="edit"]').click()
    const reopened = page.locator('.row-drawer')
    await expect(reopened).toContainText('说明.txt')
    // 新增行保存后是完成态；重新打开编辑行应恢复取消/保存
    await expect(reopened.getByRole('button', { name: '保存' })).toBeVisible()

    // 抽屉内下载成功
    const [download] = await Promise.all([
      page.waitForEvent('download'),
      reopened.getByRole('button', { name: '下载' }).click(),
    ])
    expect(download.suggestedFilename()).toBe('说明.txt')
  })

  test('表格空附件显示“添加附件”并可打开面板', async ({ page, request }) => {
    const suffix = Date.now().toString(36)
    const { tableId, headers } = await createPlainTable(request, suffix)
    const detail = await request.get(`/api/tables/${tableId}`, { headers })
    expect(detail.ok(), await detail.text()).toBeTruthy()
    const nodeId = (await detail.json()).table.node_id
    await request.post(`/api/tables/${tableId}/rows`, {
      headers,
      data: { values: { f_1: 'E2E空附件行' } },
    })

    await login(page, 'admin', ADMIN_PASSWORD)
    await page.goto(`/table/${tableId}`)
    const cell = page.locator('tbody tr', { hasText: 'E2E空附件行' })
      .locator('.data-table__attachment')
    await expect(cell).toContainText('添加附件')
    await cell.click()
    await expect(page.getByRole('dialog', { name: '附件' })).toBeVisible()
    await expect(page.getByRole('dialog', { name: '附件' }))
      .toContainText('暂无附件，点击下方上传')
  })

  test('只读用户看不到上传与删除', async ({ page, request }) => {
    const suffix = Date.now().toString(36)
    const { tableId, headers } = await createPlainTable(request, suffix)
    const detail = await request.get(`/api/tables/${tableId}`, { headers })
    expect(detail.ok(), await detail.text()).toBeTruthy()
    const nodeId = (await detail.json()).table.node_id
    const row = await request.post(`/api/tables/${tableId}/rows`, {
      headers,
      data: { values: { f_1: 'E2E只读附件行' } },
    })
    const rowId = (await row.json()).row.id
    await request.post(`/api/tables/${tableId}/rows/${rowId}/attachments`, {
      headers,
      multipart: {
        file: { name: '只读.txt', mimeType: 'text/plain', buffer: Buffer.from('x') },
      },
    })
    const username = `e2eatt${suffix}`
    const created = await request.post('/api/admin/users', {
      headers,
      data: { username, password: READONLY_PASSWORD, role: 'user' },
    })
    expect(created.ok()).toBeTruthy()
    const userId = (await created.json()).user.id
    const granted = await request.post(`/api/nodes/${nodeId}/acl`, {
      headers,
      data: {
        principal_type: 'user',
        principal_id: userId,
        permission: 'view',
      },
    })
    expect(granted.ok(), `${granted.url()} ${await granted.text()}`).toBeTruthy()

    await login(page, username, READONLY_PASSWORD)
    await page.goto(`/table/${tableId}`)
    const rowLocator = page.locator('tbody tr', { hasText: 'E2E只读附件行' })
    await expect(rowLocator).toContainText('1 个附件')
    await rowLocator.locator('.data-table__attachment').click()

    const panel = page.getByRole('dialog', { name: '附件' })
    await expect(panel).toContainText('只读.txt')
    await expect(panel.locator('input[type="file"]')).toHaveCount(0)
    await expect(panel.getByRole('button', { name: '删除' })).toHaveCount(0)
  })

  test('有附件字段时上传仍归对应字段', async ({ page, request }) => {
    const suffix = Date.now().toString(36)
    const { tableId, tableName, headers, fields } = await createAttachmentTable(request, suffix)
    const attachmentField = fields.find((field) => field.field_type === 'attachment')
    expect(attachmentField).toBeTruthy()

    const row = await request.post(`/api/tables/${tableId}/rows`, {
      headers,
      data: { values: { f_1: 'E2E字段附件行' } },
    })
    expect(row.ok()).toBeTruthy()
    const rowId = (await row.json()).row.id
    const uploaded = await request.post(`/api/tables/${tableId}/rows/${rowId}/attachments`, {
      headers,
      multipart: {
        field_id: String(attachmentField.id),
        file: { name: '字段附件.txt', mimeType: 'text/plain', buffer: Buffer.from('y') },
      },
    })
    expect(uploaded.ok()).toBeTruthy()
    expect((await uploaded.json()).attachment.field_id).toBe(attachmentField.id)

    await login(page, 'admin', ADMIN_PASSWORD)
    await page.goto(`/table/${tableId}`)
    await expect(page.getByRole('heading', { name: tableName })).toBeVisible()

    // 有附件字段时不追加虚拟列，入口落在“资料”列
    const rowLocator = page.locator('tbody tr', { hasText: 'E2E字段附件行' })
    const cell = rowLocator.locator('.data-table__attachment')
    await expect(cell).toHaveCount(1)
    await expect(cell).toContainText('1 个附件')
    await cell.click()

    const panel = page.getByRole('dialog', { name: '附件' })
    await expect(panel).toContainText('资料')
    await expect(panel).toContainText('字段附件.txt')
  })

  test('删除行确认框说明附件数量并提示先下载', async ({ page, request }) => {
    const suffix = Date.now().toString(36)
    const { tableId, headers } = await createPlainTable(request, suffix)
    const row = await request.post(`/api/tables/${tableId}/rows`, {
      headers,
      data: { values: { f_1: 'E2E待删附件行' } },
    })
    expect(row.ok()).toBeTruthy()
    const rowId = (await row.json()).row.id
    await request.post(`/api/tables/${tableId}/rows/${rowId}/attachments`, {
      headers,
      multipart: {
        file: { name: '待删.txt', mimeType: 'text/plain', buffer: Buffer.from('x') },
      },
    })
    await request.post(`/api/tables/${tableId}/rows/${rowId}/attachments`, {
      headers,
      multipart: {
        file: { name: '待删2.txt', mimeType: 'text/plain', buffer: Buffer.from('y') },
      },
    })

    await login(page, 'admin', ADMIN_PASSWORD)
    await page.goto(`/table/${tableId}`)
    const rowLocator = page.locator('tbody tr', { hasText: 'E2E待删附件行' })
    await rowLocator.locator('[data-action="remove"]').click()

    const dialog = page.getByRole('dialog', { name: '删除行' })
    await expect(dialog).toContainText(
      '删除后不可恢复，该行的 2 个附件也会一并删除，如有需要，请先下载保存',
    )
    // 取消后行仍在，避免误删
    await dialog.getByRole('button', { name: '取消' }).click()
    await expect(rowLocator).toHaveCount(1)
  })

  test('附件界面 1440/768/375 视觉核对', async ({ page, request }) => {
    const suffix = Date.now().toString(36)
    const { tableId, tableName, headers } = await createPlainTable(request, suffix)
    const row = await request.post(`/api/tables/${tableId}/rows`, {
      headers,
      data: { values: { f_1: 'E2E截图行' } },
    })
    expect(row.ok()).toBeTruthy()
    const rowId = (await row.json()).row.id
    // 1x1 透明 PNG：验证面板缩略图与签名下载链路
    const png = Buffer.from(
      'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==',
      'base64',
    )
    const uploaded = await request.post(
      `/api/tables/${tableId}/rows/${rowId}/attachments`,
      {
        headers,
        multipart: {
          file: { name: '截图.png', mimeType: 'image/png', buffer: png },
        },
      },
    )
    expect(uploaded.ok()).toBeTruthy()

    await login(page, 'admin', ADMIN_PASSWORD)
    await page.goto(`/table/${tableId}`)
    await expect(page.getByRole('heading', { name: tableName })).toBeVisible()
    const rowLocator = page.locator('tbody tr', { hasText: 'E2E截图行' })
    await expect(rowLocator.locator('.data-table__attachment')).toContainText('1 个附件')

    await page.screenshot({
      path: test.info().outputPath('p18-table-1440.png'),
      fullPage: true,
    })

    await rowLocator.locator('.data-table__attachment').click()
    const panel = page.getByRole('dialog', { name: '附件' })
    await expect(panel).toContainText('截图.png')
    await expect(panel.locator('img')).toHaveCount(1)
    await page.screenshot({
      path: test.info().outputPath('p18-panel-1440.png'),
      fullPage: true,
    })
    await panel.getByRole('button', { name: '关闭' }).click()

    await rowLocator.locator('[data-action="edit"]').click()
    const drawer = page.locator('.row-drawer')
    await expect(drawer).toContainText('截图.png')
    // 等入场动画结束再截图，避免拍到 opacity 过渡中的半透明状态
    await expect.poll(async () => (
      drawer.evaluate((node) => getComputedStyle(node).opacity)
    )).toBe('1')
    await page.screenshot({
      path: test.info().outputPath('p18-drawer-1440.png'),
      fullPage: true,
    })
    // 补拍“新增行保存后”的完成态，避免只验证编辑行
    await drawer.getByRole('button', { name: '取消' }).click()
    await page.getByRole('button', { name: '新增行' }).click()
    const createDrawer = page.locator('.row-drawer')
    await createDrawer.locator('[data-field="f_1"]').fill('E2E截图新增行')
    await createDrawer.getByRole('button', { name: '保存' }).click()
    await expect(createDrawer.getByRole('button', { name: '完成' })).toBeVisible()
    await expect.poll(async () => (
      createDrawer.evaluate((node) => getComputedStyle(node).opacity)
    )).toBe('1')
    await page.screenshot({
      path: test.info().outputPath('p18-drawer-saved-1440.png'),
      fullPage: true,
    })
    await createDrawer.getByRole('button', { name: '完成' }).click()
    await rowLocator.locator('[data-action="edit"]').click()
    await expect(drawer.getByRole('button', { name: '保存' })).toBeVisible()

    await page.setViewportSize({ width: 768, height: 900 })
    await expect.poll(async () => (
      drawer.evaluate((node) => getComputedStyle(node).opacity)
    )).toBe('1')
    await page.screenshot({
      path: test.info().outputPath('p18-drawer-768.png'),
      fullPage: true,
    })

    await page.setViewportSize({ width: 375, height: 812 })
    await expect.poll(async () => (
      drawer.evaluate((node) => getComputedStyle(node).opacity)
    )).toBe('1')
    await page.screenshot({
      path: test.info().outputPath('p18-drawer-375.png'),
      fullPage: true,
    })

    // 375 档再从表格入口打开面板，确认缩略图与上传按钮不被裁切
    await drawer.getByRole('button', { name: '取消' }).click()
    await rowLocator.locator('.data-table__attachment').click()
    await expect(panel).toBeVisible()
    await page.screenshot({
      path: test.info().outputPath('p18-panel-375.png'),
      fullPage: true,
    })
  })
})
