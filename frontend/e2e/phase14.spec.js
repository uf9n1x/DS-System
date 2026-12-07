/**
 * 阶段十四 E2E：试用问题收口。
 *
 * 本文件当前覆盖 P14-01 弹窗输入焦点与 P14-02 授权面板中文化，
 * 全部断言基于真实浏览器状态，不复用 jsdom 中不可信的假绿。
 */
import { expect, test } from '@playwright/test'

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
