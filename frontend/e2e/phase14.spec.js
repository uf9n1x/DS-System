/**
 * 阶段十四 E2E：试用问题收口。
 *
 * 本文件当前覆盖 P14-01 弹窗输入焦点与 P14-02 授权面板中文化，
 * 全部断言基于真实浏览器状态，不复用 jsdom 中不可信的假绿。
 */
import { expect, test } from '@playwright/test'
import { readFile } from 'node:fs/promises'

const ADMIN_PASSWORD = process.env.DS_ADMIN_PASSWORD

test.skip(!ADMIN_PASSWORD, '需要设置 DS_ADMIN_PASSWORD 才能运行 E2E')

/**
 * 页面登录：等待进入分类根目录，后续用例复用同一浏览器上下文。
 *
 * @param {import('@playwright/test').Page} page 页面实例
 * @returns {Promise<void>}
 */
async function login(page) {
  await page.goto('/login')
  await page.getByLabel('用户名').fill('admin')
  await page.getByLabel('密码').fill(ADMIN_PASSWORD)
  await page.getByRole('button', { name: '登录' }).click()
  await page.waitForURL(/\/(category\/root|change-password)/)
}

/**
 * 通过 API 造一个可管理的分类节点。
 *
 * @param {import('@playwright/test').APIRequestContext} request 请求上下文
 * @param {string} prefix 名称前缀，便于定位残留数据
 * @returns {Promise<{id: number, name: string}>} 节点 ID 与名称
 */
async function createCategory(request, prefix) {
  const suffix = Date.now().toString(36)
  const loginResponse = await request.post('/api/auth/login', {
    data: { username: 'admin', password: ADMIN_PASSWORD },
  })
  expect(loginResponse.ok()).toBeTruthy()
  const headers = {
    Authorization: `Bearer ${(await loginResponse.json()).access_token}`,
  }
  const name = `${prefix}-${suffix}`
  const response = await request.post('/api/nodes', {
    headers,
    data: { parent_id: null, node_type: 'category', name },
  })
  expect(response.ok()).toBeTruthy()
  const payload = await response.json()
  return { id: payload.node.id, name }
}

/**
 * 通过 API 上传一份文档到指定分类。
 *
 * @param {import('@playwright/test').APIRequestContext} request 请求上下文
 * @param {Record<string, string>} headers 认证头
 * @param {number} parentId 父分类 ID
 * @param {string} title 文档标题
 * @param {string} filename 原始文件名
 * @param {Buffer} buffer 文件内容
 * @param {string} mimeType MIME 类型
 * @returns {Promise<number>} 新建文档 ID
 */
async function uploadDocument(
  request, headers, parentId, title, filename, buffer, mimeType,
) {
  const response = await request.post('/api/documents', {
    headers,
    multipart: {
      parent_id: String(parentId),
      title,
      file: { name: filename, mimeType, buffer },
    },
  })
  expect(response.ok()).toBeTruthy()
  return (await response.json()).document.id
}

/**
 * 读取当前焦点元素的标签、文本、所在弹层与输入值。
 *
 * @param {import('@playwright/test').Page} page 页面实例
 * @returns {Promise<{tag: string, text: string, inDialog: boolean, value: string}>}
 */
async function activeElementInfo(page) {
  return page.evaluate(() => {
    const element = document.activeElement
    return {
      tag: element?.tagName || '',
      text: (element?.textContent || '').trim(),
      inDialog: Boolean(element?.closest('[role="dialog"]')),
      value: element?.value ?? '',
    }
  })
}

/**
 * 打开分类页「更多」菜单并点击指定菜单项。
 *
 * @param {import('@playwright/test').Page} page 页面实例
 * @param {string} itemName 菜单项文案
 * @returns {Promise<void>}
 */
async function clickMoreAction(page, itemName) {
  await page.getByRole('button', { name: '更多' }).click()
  await expect(page.locator('[role="menu"]')).toBeVisible()
  await page.getByRole('menuitem', { name: itemName }).click()
}

test.describe('P14-01 弹窗输入焦点', () => {
  test('新建子分类打开后焦点在输入框，可直接键盘输入', async ({ page, request }) => {
    const node = await createCategory(request, 'E2E焦点子分类')
    await login(page)
    await page.goto(`/category/${node.id}`)

    await clickMoreAction(page, '新建子分类')
    const dialog = page.getByRole('dialog', { name: '新建子分类' })
    await expect(dialog).toBeVisible()

    // 打开后焦点必须直接落在弹层输入框，而不是「更多」按钮
    await expect.poll(async () => (await activeElementInfo(page)).tag).toBe('INPUT')
    const focus = await activeElementInfo(page)
    expect(focus.inDialog).toBe(true)

    // 不点击输入框，直接键盘输入也必须能看到值
    await page.keyboard.type('焦点直接可见')
    await expect(dialog.locator('input')).toHaveValue('焦点直接可见')

    await page.keyboard.press('Escape')
    await expect(dialog).toHaveCount(0)
  })

  test('分类页重命名打开后焦点在输入框，默认值全选且可直接替换', async ({ page, request }) => {
    const node = await createCategory(request, 'E2E焦点重命名')
    await login(page)
    await page.goto(`/category/${node.id}`)

    await clickMoreAction(page, '重命名')
    const dialog = page.getByRole('dialog', { name: '重命名' })
    await expect(dialog).toBeVisible()
    const input = dialog.locator('input')

    await expect.poll(async () => (await activeElementInfo(page)).tag).toBe('INPUT')
    await expect(input).toHaveValue(node.name)
    // 默认值必须整体选中，键盘输入才会替换而不是追加
    await expect.poll(async () => input.evaluate((element) => (
      element.selectionStart === 0 && element.selectionEnd === element.value.length
    ))).toBe(true)

    await page.keyboard.type('重命名直接输入')
    await expect(input).toHaveValue('重命名直接输入')

    await page.keyboard.press('Escape')
    await expect(dialog).toHaveCount(0)
  })

  test('分类页删除确认打开后焦点不在「更多」，确认按钮可点击', async ({ page, request }) => {
    const node = await createCategory(request, 'E2E焦点删除')
    await login(page)
    await page.goto(`/category/${node.id}`)

    await clickMoreAction(page, '删除')
    const dialog = page.getByRole('dialog', { name: '删除分类' })
    await expect(dialog).toBeVisible()

    // 焦点必须落在确认弹层内，不能被已关闭菜单抢回「更多」按钮
    await expect.poll(async () => {
      const focus = await activeElementInfo(page)
      return focus.inDialog && focus.text.includes('取消')
    }).toBe(true)

    const confirmButton = dialog.getByRole('button', { name: '删除' })
    await expect(confirmButton).toBeEnabled()
    await confirmButton.click()
    await expect(dialog).toHaveCount(0)
    await page.waitForURL(/\/category\/root/)
  })
})

test.describe('P14-02 授权面板中文化', () => {
  test('当前权限、可授范围与下拉选项均显示中文', async ({ page, request }) => {
    const suffix = Date.now().toString(36)
    const loginResponse = await request.post('/api/auth/login', {
      data: { username: 'admin', password: ADMIN_PASSWORD },
    })
    expect(loginResponse.ok()).toBeTruthy()
    const headers = {
      Authorization: `Bearer ${(await loginResponse.json()).access_token}`,
    }

    const categoryResponse = await request.post('/api/nodes', {
      headers,
      data: { parent_id: null, node_type: 'category', name: `E2E权限-${suffix}` },
    })
    expect(categoryResponse.ok()).toBeTruthy()
    const categoryId = (await categoryResponse.json()).node.id

    const userResponse = await request.post('/api/admin/users', {
      headers,
      data: {
        username: `e2eacl${suffix}`,
        password: `Pw-${suffix}-123!`,
        role: 'user',
      },
    })
    expect(userResponse.ok()).toBeTruthy()
    const userId = (await userResponse.json()).user.id

    // 给测试用户授只读；管理员自身仍是可管理，可授范围覆盖三档
    const grantResponse = await request.post(`/api/nodes/${categoryId}/acl`, {
      headers,
      data: {
        principal_type: 'user',
        principal_id: userId,
        permission: 'view',
      },
    })
    expect(grantResponse.ok()).toBeTruthy()

    await login(page)
    await page.goto(`/category/${categoryId}`)
    await clickMoreAction(page, '授权')

    const panel = page.locator('[data-test="acl-panel"]')
    await expect(panel).toBeVisible()
    await expect(panel).toContainText('当前有效权限：可管理')
    await expect(panel).toContainText('可授范围：只读 / 可编辑 / 可管理')

    const directSelect = panel.locator('select').first()
    await expect(directSelect.locator('option')).toHaveText(['只读', '可编辑', '可管理'])
    const optionValues = await directSelect.locator('option').evaluateAll(
      (options) => options.map((option) => option.value),
    )
    expect(optionValues).toEqual(['view', 'edit', 'manage'])

    // 面板内不得出现裸枚举；用精确文本断言，避免整页扫描误伤
    for (const raw of ['view', 'edit', 'manage']) {
      await expect(panel.getByText(raw, { exact: true })).toHaveCount(0)
    }
  })
})

test.describe('P14-03 列表类型与来源识别', () => {
  test('分类页卡片无需点开即可读出扩展名与字段/行数', async ({ page, request }) => {
    const suffix = Date.now().toString(36)
    const loginResponse = await request.post('/api/auth/login', {
      data: { username: 'admin', password: ADMIN_PASSWORD },
    })
    expect(loginResponse.ok()).toBeTruthy()
    const headers = {
      Authorization: `Bearer ${(await loginResponse.json()).access_token}`,
    }

    const categoryResponse = await request.post('/api/nodes', {
      headers,
      data: {
        parent_id: null,
        node_type: 'category',
        name: `E2E类型识别-${suffix}`,
      },
    })
    expect(categoryResponse.ok()).toBeTruthy()
    const categoryId = (await categoryResponse.json()).node.id

    const mdTitle = `E2E说明文档-${suffix}`
    const pdfTitle = `E2E制度文件-${suffix}`
    const xlsxTitle = `E2E台账文件-${suffix}`
    await uploadDocument(
      request, headers, categoryId, mdTitle,
      `notes-${suffix}.md`, Buffer.from('# 标题\n\n正文', 'utf-8'),
      'text/markdown',
    )
    await uploadDocument(
      request, headers, categoryId, pdfTitle,
      `rules-${suffix}.pdf`, Buffer.from('%PDF-1.4\n%%EOF\n'),
      'application/pdf',
    )
    await uploadDocument(
      request, headers, categoryId, xlsxTitle,
      `ledger-${suffix}.xlsx`, Buffer.from('PK\u0003\u0004'),
      'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )

    const tableName = `E2E人员台账-${suffix}`
    const tableResponse = await request.post('/api/tables', {
      headers,
      data: {
        parent_id: categoryId,
        display_name: tableName,
        fields: [
          { display_name: '姓名', field_type: 'text' },
          { display_name: '数量', field_type: 'int' },
          { display_name: '备注', field_type: 'text' },
        ],
      },
    })
    expect(tableResponse.ok()).toBeTruthy()
    const tableId = (await tableResponse.json()).table.id
    for (const name of ['甲', '乙']) {
      const row = await request.post(`/api/tables/${tableId}/rows`, {
        headers,
        data: { values: { f_1: name, f_2: 1, f_3: 'E2E' } },
      })
      expect(row.ok()).toBeTruthy()
    }

    await login(page)
    await page.goto(`/category/${categoryId}`)

    const mdCard = page.locator('.content-card', { hasText: mdTitle })
    await expect(mdCard).toContainText('MD')
    const pdfCard = page.locator('.content-card', { hasText: pdfTitle })
    await expect(pdfCard).toContainText('PDF')
    const xlsxCard = page.locator('.content-card', { hasText: xlsxTitle })
    await expect(xlsxCard).toContainText('XLSX')

    const tableCard = page.locator('.content-card', { hasText: tableName })
    await expect(tableCard).toContainText('数据库表')
    await expect(tableCard).toContainText('3 字段')
    await expect(tableCard).toContainText('2 行')

    await page.screenshot({
      path: test.info().outputPath('p14-03-card-meta.png'),
      fullPage: true,
    })
  })
})

/**
 * 登录 API 并返回认证头，供本阶段造数使用。
 *
 * @param {import('@playwright/test').APIRequestContext} request 请求上下文
 * @returns {Promise<Record<string, string>>} Authorization 请求头
 */
async function apiHeaders(request) {
  const response = await request.post('/api/auth/login', {
    data: { username: 'admin', password: ADMIN_PASSWORD },
  })
  expect(response.ok()).toBeTruthy()
  return {
    Authorization: `Bearer ${(await response.json()).access_token}`,
  }
}

/**
 * 通过 API 造一张 40 字段资料表，并按需写入若干行。
 *
 * @param {import('@playwright/test').APIRequestContext} request 请求上下文
 * @param {Array<Record<string, unknown>>} rows 待写入的行值
 * @returns {Promise<{tableId: number, tableName: string}>} 表 ID 与表名
 */
async function createFortyFieldTable(request, rows) {
  const suffix = Date.now().toString(36)
  const headers = await apiHeaders(request)
  const categoryResponse = await request.post('/api/nodes', {
    headers,
    data: {
      parent_id: null,
      node_type: 'category',
      name: `E2E四十字段根-${suffix}`,
    },
  })
  expect(categoryResponse.ok()).toBeTruthy()
  const categoryId = (await categoryResponse.json()).node.id
  const tableName = `E2E四十字段表-${suffix}`
  const fields = Array.from({ length: 40 }, (_, index) => ({
    display_name: `字段${String(index + 1).padStart(2, '0')}`,
    field_type: 'text',
  }))
  const tableResponse = await request.post('/api/tables', {
    headers,
    data: {
      parent_id: categoryId,
      display_name: tableName,
      fields,
    },
  })
  expect(tableResponse.ok()).toBeTruthy()
  const tableId = (await tableResponse.json()).table.id
  for (const values of rows) {
    const rowResponse = await request.post(`/api/tables/${tableId}/rows`, {
      headers,
      data: { values },
    })
    expect(rowResponse.ok()).toBeTruthy()
  }
  return { tableId, tableName }
}

test.describe('P14-04 多字段资料表', () => {
  test.use({ viewport: { width: 1280, height: 720 } })

  test('40 字段表工具栏收起，表格进入首屏且可横向滚动', async ({ page, request }) => {
    const { tableId, tableName } = await createFortyFieldTable(request, [
      { f_1: 'E2E首行', f_2: '字段二' },
    ])
    await login(page)
    await page.goto(`/table/${tableId}`)

    await expect(page.getByRole('heading', { name: tableName })).toBeVisible()
    await expect(page.locator('.data-table tbody tr')).toHaveCount(1)
    await expect(page.locator('[data-test="filter-toggle"]')).toBeVisible()
    await expect(page.locator('[data-test="filter-panel"]')).toHaveCount(0)

    const toolbarHeight = await page.locator('[data-test="filter-toolbar"]')
      .evaluate((element) => element.getBoundingClientRect().height)
    expect(toolbarHeight).toBeLessThanOrEqual(120)

    const tableTop = await page.locator('.data-table')
      .evaluate((element) => element.getBoundingClientRect().top)
    expect(tableTop).toBeLessThanOrEqual(420)

    const scroll = await page.locator('.data-table__scroll').evaluate((element) => ({
      scrollWidth: element.scrollWidth,
      clientWidth: element.clientWidth,
    }))
    expect(scroll.scrollWidth).toBeGreaterThan(scroll.clientWidth)

    await page.screenshot({
      path: test.info().outputPath('p14-04-first-screen.png'),
      fullPage: true,
    })

    // 横向滚动后，复选框首列与操作列仍应分别贴住两侧
    const sticky = await page.locator('.data-table__scroll').evaluate(async (element) => {
      element.scrollLeft = Math.floor((element.scrollWidth - element.clientWidth) / 2)
      await new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve)))
      const scrollRect = element.getBoundingClientRect()
      // 吸左列已从首个业务字段迁移为复选框列
      const firstCell = element.querySelector('tbody td.data-table__sticky-left')
      const actionCell = element.querySelector('tbody .data-table__sticky-right')
      const firstBusinessCell = element.querySelector('tbody td[data-field="f_1"]')
      return {
        scrollLeft: element.scrollLeft,
        leftOffset: firstCell.getBoundingClientRect().left - scrollRect.left,
        rightOffset: scrollRect.right - actionCell.getBoundingClientRect().right,
        firstBusinessSticky: firstBusinessCell.classList.contains('data-table__sticky-left'),
      }
    })
    expect(sticky.scrollLeft).toBeGreaterThan(0)
    expect(Math.abs(sticky.leftOffset)).toBeLessThanOrEqual(1)
    expect(Math.abs(sticky.rightOffset)).toBeLessThanOrEqual(1)
    expect(sticky.firstBusinessSticky).toBe(false)
  })

  test('操作列 sticky 中心点可命中，点击后打开行编辑抽屉', async ({ page, request }) => {
    const { tableId } = await createFortyFieldTable(request, [
      { f_1: 'E2E操作行' },
    ])
    await login(page)
    await page.goto(`/table/${tableId}`)

    const editButton = page.locator('.data-table tbody tr').first()
      .locator('[data-action="edit"]')
    await expect(editButton).toBeVisible()
    const box = await editButton.boundingBox()
    expect(box).not.toBeNull()
    const point = {
      x: box.x + box.width / 2,
      y: box.y + box.height / 2,
    }
    const hit = await page.evaluate(({ x, y }) => {
      const element = document.elementFromPoint(x, y)
      return {
        isEditButton: Boolean(element?.closest('[data-action="edit"]')),
        action: element?.closest('[data-action="edit"]')?.getAttribute('data-action'),
      }
    }, point)
    expect(hit.isEditButton).toBe(true)
    expect(hit.action).toBe('edit')

    await page.mouse.click(point.x, point.y)
    await expect(page.getByRole('dialog', { name: '编辑行' })).toBeVisible()

    await page.screenshot({
      path: test.info().outputPath('p14-04-sticky-action.png'),
      fullPage: true,
    })
  })

  test('筛选面板应用后表格行数变化并出现条件 chips', async ({ page, request }) => {
    const { tableId } = await createFortyFieldTable(request, [
      { f_1: 'E2E甲' },
      { f_1: 'E2E乙' },
    ])
    await login(page)
    await page.goto(`/table/${tableId}`)
    await expect(page.locator('.data-table tbody tr')).toHaveCount(2)

    await page.locator('[data-test="filter-toggle"]').click()
    const panel = page.locator('[data-test="filter-panel"]')
    await expect(panel).toBeVisible()
    await expect(panel.locator('input')).toHaveCount(40)
    await expect(panel).toHaveCSS('opacity', '1')
    await page.screenshot({
      path: test.info().outputPath('p14-04-filter-panel.png'),
      fullPage: true,
    })

    await panel.getByLabel('筛选字段01').fill('E2E甲')
    await panel.locator('[data-test="filter-apply"]').click()
    await expect(panel).toHaveCount(0)
    await expect(page.locator('.data-table tbody tr')).toHaveCount(1)
    await expect(page.locator('.table-view__meta')).toContainText('1 行')

    const chips = page.locator('[data-test="active-filters"]')
    await expect(chips).toBeVisible()
    await expect(chips).toContainText('字段01')
    await expect(chips).toContainText('E2E甲')

    await page.screenshot({
      path: test.info().outputPath('p14-04-filter-applied.png'),
      fullPage: true,
    })
  })
})

/**
 * 通过 API 造一张同时含附件与日期字段的资料表。
 *
 * @param {import('@playwright/test').APIRequestContext} request 请求上下文
 * @returns {Promise<{tableId: number, tableName: string}>} 表 ID 与表名
 */
async function createAttachmentDateTable(request) {
  const suffix = Date.now().toString(36)
  const headers = await apiHeaders(request)
  const categoryResponse = await request.post('/api/nodes', {
    headers,
    data: {
      parent_id: null,
      node_type: 'category',
      name: `E2E下载模板根-${suffix}`,
    },
  })
  expect(categoryResponse.ok()).toBeTruthy()
  const categoryId = (await categoryResponse.json()).node.id
  const tableName = `E2E下载模板表-${suffix}`
  const tableResponse = await request.post('/api/tables', {
    headers,
    data: {
      parent_id: categoryId,
      display_name: tableName,
      fields: [
        { display_name: '名称', field_type: 'text' },
        { display_name: '附件', field_type: 'attachment' },
        { display_name: '日期', field_type: 'date' },
      ],
    },
  })
  expect(tableResponse.ok()).toBeTruthy()
  const tableId = (await tableResponse.json()).table.id
  const rowResponse = await request.post(`/api/tables/${tableId}/rows`, {
    headers,
    data: { values: { f_1: 'E2E导出样例' } },
  })
  expect(rowResponse.ok()).toBeTruthy()
  return { tableId, tableName }
}

test.describe('P14-05 下载导入模板响应头', () => {
  test('含附件与日期字段时模板可下载并显示中文提示', async ({ page, request }) => {
    const { tableId, tableName } = await createAttachmentDateTable(request)
    await login(page)
    await page.goto(`/table/${tableId}`)
    await expect(page.getByRole('heading', { name: tableName })).toBeVisible()

    await page.getByRole('button', { name: '更多' }).click()
    const [download] = await Promise.all([
      page.waitForEvent('download'),
      page.getByRole('menuitem', { name: '下载导入模板' }).click(),
    ])
    expect(download.suggestedFilename()).toMatch(/\.xlsx$/)
    const savedPath = test.info().outputPath('p14-05-template.xlsx')
    await download.saveAs(savedPath)
    const content = await readFile(savedPath)
    expect(content.length).toBeGreaterThan(0)

    // 提示由 percent-encoded 响应头解码而来，不得因 latin-1 编码问题丢失
    await expect(page.getByText(/页面单独上传|日期请填/)).toBeVisible()
  })
})

test.describe('P14-06 导出含附件文件名', () => {
  test('普通导出为 xlsx，含附件导出为可识别的 zip', async ({ page, request }) => {
    const { tableId, tableName } = await createAttachmentDateTable(request)
    await login(page)
    await page.goto(`/table/${tableId}`)
    await expect(page.getByRole('heading', { name: tableName })).toBeVisible()

    const [xlsxDownload] = await Promise.all([
      page.waitForEvent('download'),
      page.getByRole('button', { name: '导出', exact: true }).click(),
    ])
    expect(xlsxDownload.suggestedFilename()).toMatch(/\.xlsx$/)

    await page.getByRole('button', { name: '更多' }).click()
    const [zipDownload] = await Promise.all([
      page.waitForEvent('download'),
      page.getByRole('menuitem', { name: '导出含附件（ZIP）' }).click(),
    ])
    expect(zipDownload.suggestedFilename()).toMatch(/\.zip$/)
    const savedPath = test.info().outputPath('p14-06-attachments.zip')
    await zipDownload.saveAs(savedPath)
    const content = await readFile(savedPath)
    expect(content.subarray(0, 4)).toEqual(Buffer.from([0x50, 0x4b, 0x03, 0x04]))
    await expect(page.getByText('ZIP 内含 Excel 与附件')).toBeVisible()
  })
})

/**
 * 以指定账号登录，供只读视角用例复用。
 *
 * @param {import('@playwright/test').Page} page 页面实例
 * @param {string} username 用户名
 * @param {string} password 密码
 * @returns {Promise<void>}
 */
async function loginAs(page, username, password) {
  await page.goto('/login')
  await page.getByLabel('用户名').fill(username)
  await page.getByLabel('密码').fill(password)
  await page.getByRole('button', { name: '登录' }).click()
  await page.waitForURL(/\/(category\/root|change-password)/)
}

test.describe('P14-07 只读 Markdown 预览', () => {
  test('view 用户可看到净化后的标题、正文与图片，脚本不执行', async ({ page, request }) => {
    const suffix = Date.now().toString(36)
    const headers = await apiHeaders(request)
    const dataImage = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+ip1sAAAAASUVORK5CYII='

    const categoryResponse = await request.post('/api/nodes', {
      headers,
      data: {
        parent_id: null,
        node_type: 'category',
        name: `E2E只读Markdown-${suffix}`,
      },
    })
    expect(categoryResponse.ok()).toBeTruthy()
    const categoryId = (await categoryResponse.json()).node.id

    const markdown = [
      '# E2E Markdown 标题',
      '',
      '正文段落。',
      '',
      '<script>window.__pwned=true</script>',
      '',
      `![图](${dataImage})`,
      '',
      '![相对](images/a.png)',
    ].join('\n')
    const documentId = await uploadDocument(
      request, headers, categoryId,
      `E2E只读文档-${suffix}`, `readonly-${suffix}.md`,
      Buffer.from(markdown, 'utf-8'), 'text/markdown',
    )

    const password = `Pw-${suffix}-123!`
    const userResponse = await request.post('/api/admin/users', {
      headers,
      data: {
        username: `e2eview${suffix}`,
        password,
        role: 'user',
      },
    })
    expect(userResponse.ok()).toBeTruthy()
    const userId = (await userResponse.json()).user.id
    const grantResponse = await request.post(`/api/nodes/${categoryId}/acl`, {
      headers,
      data: {
        principal_type: 'user',
        principal_id: userId,
        permission: 'view',
      },
    })
    expect(grantResponse.ok()).toBeTruthy()

    await loginAs(page, `e2eview${suffix}`, password)
    await page.goto(`/document/${documentId}`)

    const article = page.locator('.reader__markdown')
    await expect(article).toBeVisible()
    await expect(article.locator('h1')).toHaveText('E2E Markdown 标题')
    await expect(article).toContainText('正文段落。')
    await expect(article.locator(`img[src^="data:image"]`)).toHaveCount(1)
    await expect(article.locator('img')).toHaveCount(1)
    await expect(article).toContainText('相对路径图片需改为可访问链接')
    await expect(article).toContainText('（图片：相对')

    // 只读用户不得出现编辑入口，脚本与 iframe 也绝不能进入 DOM
    await expect(page.locator('[data-action="edit"]')).toHaveCount(0)
    await expect(article.locator('script')).toHaveCount(0)
    await expect(article.locator('iframe')).toHaveCount(0)
    expect(await page.evaluate(() => window.__pwned)).toBeUndefined()

    await page.screenshot({
      path: test.info().outputPath('p14-07-readonly-markdown.png'),
      fullPage: true,
    })
  })
})
