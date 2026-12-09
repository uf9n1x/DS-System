import { expect, test } from '@playwright/test'
import { typeIntoEditor } from './helpers.js'

const ADMIN_PASSWORD = process.env.DS_ADMIN_PASSWORD
const E2E_USER_PASSWORD = '{{SECRET_e2euser1}}'

test.skip(!ADMIN_PASSWORD, '需要设置 DS_ADMIN_PASSWORD 才能运行 E2E')

const state = {
  adminToken: '',
  rootId: null,
  rootName: '',
  protectedId: null,
  protectedName: '',
  requestRootId: null,
  requestRootName: '',
  tableId: null,
  tableName: '',
  documentId: null,
  documentName: '',
  mdDocumentId: null,
  mdDocumentName: '',
  userId: null,
}

// 通过 API 登录并返回鉴权头
async function apiLogin(request, username, password) {
  const response = await request.post('/api/auth/login', {
    data: { username, password },
  })
  expect(response.ok()).toBeTruthy()
  const body = await response.json()
  return {
    token: body.access_token,
    headers: { Authorization: `Bearer ${body.access_token}` },
  }
}

// 页面登录
async function login(page, username, password, expectSuccess = true) {
  await page.goto('/login')
  await page.getByLabel('用户名').fill(username)
  await page.getByLabel('密码').fill(password)
  await page.getByRole('button', { name: '登录' }).click()
  if (expectSuccess) {
    await page.waitForURL(/\/(category\/root|change-password)/)
  }
}

test.beforeAll(async ({ request }) => {
  const admin = await apiLogin(request, 'admin', ADMIN_PASSWORD)
  state.adminToken = admin.token
  const headers = admin.headers
  const suffix = Date.now().toString(36)
  state.rootName = `E2E资料库-${suffix}`
  state.protectedName = `E2E受保护-${suffix}`
  state.requestRootName = `E2E申请根-${suffix}`
  state.tableName = `E2E表-${suffix}`
  state.documentName = `E2E文档-${suffix}`
  state.mdDocumentName = `E2E Markdown 文档-${suffix}`

  const root = await request.post('/api/nodes', {
    headers,
    data: { parent_id: null, node_type: 'category', name: state.rootName },
  })
  expect(root.ok()).toBeTruthy()
  state.rootId = (await root.json()).node.id

  const protectedNode = await request.post('/api/nodes', {
    headers,
    data: {
      parent_id: state.rootId,
      node_type: 'category',
      name: state.protectedName,
      is_confidential: true,
    },
  })
  expect(protectedNode.ok()).toBeTruthy()
  state.protectedId = (await protectedNode.json()).node.id

  const requestRoot = await request.post('/api/nodes', {
    headers,
    data: {
      parent_id: null,
      node_type: 'category',
      name: state.requestRootName,
    },
  })
  expect(requestRoot.ok()).toBeTruthy()
  state.requestRootId = (await requestRoot.json()).node.id

  const requestNode = await request.post('/api/nodes', {
    headers,
    data: {
      parent_id: state.requestRootId,
      node_type: 'category',
      name: `E2E申请-${suffix}`,
    },
  })
  expect(requestNode.ok()).toBeTruthy()
  state.requestNodeId = (await requestNode.json()).node.id

  const table = await request.post('/api/tables', {
    headers,
    data: {
      parent_id: state.rootId,
      display_name: state.tableName,
      fields: [
        { display_name: '姓名', field_type: 'text' },
        { display_name: '数量', field_type: 'int' },
      ],
    },
  })
  expect(table.ok()).toBeTruthy()
  state.tableId = (await table.json()).table.id
  await request.post(`/api/tables/${state.tableId}/rows`, {
    headers,
    data: { values: { f_1: 'E2E行', f_2: 1 } },
  })

  const document = await request.post('/api/documents', {
    headers,
    multipart: {
      parent_id: String(state.rootId),
      title: state.documentName,
      file: {
        name: 'e2e.txt',
        mimeType: 'text/plain',
        buffer: Buffer.from('E2E 文档正文'),
      },
    },
  })
  expect(document.ok()).toBeTruthy()
  state.documentId = (await document.json()).document.id

  const mdDocument = await request.post('/api/documents', {
    headers,
    multipart: {
      parent_id: String(state.rootId),
      title: state.mdDocumentName,
      file: {
        name: 'e2e.md',
        mimeType: 'text/markdown',
        buffer: Buffer.from('# E2E Markdown 正文'),
      },
    },
  })
  expect(mdDocument.ok()).toBeTruthy()
  state.mdDocumentId = (await mdDocument.json()).document.id

  const user = await request.post('/api/admin/users', {
    headers,
    data: {
      username: `e2euser${suffix}`,
      password: E2E_USER_PASSWORD,
      role: 'user',
    },
  })
  expect(user.ok()).toBeTruthy()
  state.userId = (await user.json()).user.id
  state.userName = `e2euser${suffix}`

  const grant = await request.post(`/api/nodes/${state.rootId}/acl`, {
    headers,
    data: {
      principal_type: 'user',
      principal_id: state.userId,
      permission: 'view',
    },
  })
  expect(grant.ok()).toBeTruthy()
})

// 清理已移到 playwright.config.js 的 globalTeardown：
// 原先挂在这里会随文件执行顺序漏清后续 spec 造的数据（2026-12-07 修）。

test('管理员登录后看到分类树', async ({ page }) => {
  await login(page, 'admin', ADMIN_PASSWORD)
  await expect(page).toHaveURL(/\/category\/root/)
  await expect(page.getByText(state.rootName).first()).toBeVisible()
})

test('管理员可打开受保护分类', async ({ page }) => {
  await login(page, 'admin', ADMIN_PASSWORD)
  await page.goto(`/category/${state.protectedId}`)
  await expect(page.getByRole('heading', { name: state.protectedName })).toBeVisible()
})

test('资料表详情与行数据可打开', async ({ page }) => {
  await login(page, 'admin', ADMIN_PASSWORD)
  await page.goto(`/table/${state.tableId}`)
  await expect(page.getByText(state.tableName).first()).toBeVisible()
  await expect(page.getByText('E2E行')).toBeVisible()
})

test('资料表可新增行并进入字段设计', async ({ page }) => {
  await login(page, 'admin', ADMIN_PASSWORD)
  await page.goto(`/table/${state.tableId}`)

  await page.getByRole('button', { name: '新增行' }).click()
  const drawer = page.getByRole('dialog', { name: '新增行' })
  await expect(drawer).toBeVisible()
  await drawer.locator('[data-field="f_1"]').fill('E2E新增行')
  await drawer.locator('[data-field="f_2"]').fill('7')
  await drawer.getByRole('button', { name: '保存' }).click()
  await expect(page.getByText('E2E新增行')).toBeVisible()
  // 阶段十八起新增行保存后抽屉保持打开，用“完成”关闭以便继续下一步
  await page.locator('.row-drawer').getByRole('button', { name: '完成' }).click()
  await expect(page.locator('.row-drawer')).toHaveCount(0)

  await page.getByRole('button', { name: '更多' }).click()
  await page.getByRole('menuitem', { name: '字段设计' }).click()
  await expect(page.getByRole('heading', { name: state.tableName })).toBeVisible()
  await expect(page.getByText('字段设置')).toBeVisible()
})

test('文档详情可打开', async ({ page }) => {
  await login(page, 'admin', ADMIN_PASSWORD)
  await page.goto(`/document/${state.documentId}`)
  await expect(page.getByRole('heading', { name: state.documentName })).toBeVisible()
  await expect(page.getByText(/E2E 文档正文/).first()).toBeVisible()
  await page.getByRole('button', { name: '编辑' }).click()
  await expect(page.locator('textarea[aria-label="正文"]')).toHaveValue(/E2E 文档正文/)
})

test('文档可编辑保存并生成新版本', async ({ page }) => {
  await login(page, 'admin', ADMIN_PASSWORD)
  await page.goto(`/document/${state.documentId}`)
  await expect(page.getByText('v1').first()).toBeVisible()

  await page.getByRole('button', { name: '编辑' }).click()
  const editor = page.locator('textarea[aria-label="正文"]')
  await editor.fill('E2E 文档正文（已编辑）')
  await page.getByRole('button', { name: '保存' }).click()

  await expect(page.getByText('v2').first()).toBeVisible()
  await expect(page.getByText('E2E 文档正文（已编辑）')).toBeVisible()
})

test('Markdown 文档可编辑保存并生成新版本', async ({ page }) => {
  await login(page, 'admin', ADMIN_PASSWORD)
  await page.goto(`/document/${state.mdDocumentId}`)
  await expect(page.getByText('v1').first()).toBeVisible()

  await page.getByRole('button', { name: '编辑' }).click()
  const editor = page.locator(
    '[data-test="md-editor"] [contenteditable="true"][aria-label="正文"]',
  )
  await expect(editor).toContainText(/E2E Markdown 正文/)
  await typeIntoEditor(editor, 'E2E Markdown 正文（已编辑）')
  await page.getByRole('button', { name: '保存' }).click()

  await expect(page.getByText('v2').first()).toBeVisible()
  await expect(page.getByText('E2E Markdown 正文（已编辑）')).toBeVisible()
})

test('文档下载走带鉴权的 Blob 请求', async ({ page }) => {
  await login(page, 'admin', ADMIN_PASSWORD)
  await page.goto(`/document/${state.documentId}`)
  const request = page.waitForRequest((item) => (
    item.url().includes('/download') && item.method() === 'GET'
  ))
  await page.getByRole('button', { name: '下载', exact: true }).first().click()
  const sent = await request
  expect(sent.headers().authorization).toMatch(/^Bearer /)
  await expect(page.getByText('下载失败')).toHaveCount(0)
})

test('新建子分类成功', async ({ page }) => {
  await login(page, 'admin', ADMIN_PASSWORD)
  await page.goto(`/category/${state.rootId}`)
  const name = `E2E子分类-${Date.now().toString(36)}`
  await page.getByRole('button', { name: '更多' }).click()
  await page.getByRole('menuitem', { name: '新建子分类' }).click()
  await page.getByRole('dialog').locator('input').fill(name)
  await page.getByRole('dialog').getByRole('button', { name: '确定' }).click()
  await expect(page.getByText(name).first()).toBeVisible()
})

test('分类页可筛选并打开建表抽屉', async ({ page }) => {
  await login(page, 'admin', ADMIN_PASSWORD)
  await page.goto(`/category/${state.rootId}`)

  await expect(page.getByText(state.tableName)).toBeVisible()
  await page.locator('[aria-label="内容筛选"] button', { hasText: '文档' }).click()
  await expect(page.getByText(state.tableName)).toHaveCount(0)
  await expect(page.getByText(state.documentName)).toBeVisible()

  await page.locator('[aria-label="内容筛选"] button', { hasText: '全部' }).click()
  await page.getByRole('button', { name: '新建资料表' }).click()
  const drawer = page.getByRole('dialog', { name: '新建资料表' })
  await expect(drawer).toBeVisible()
  await drawer.locator('#wizard-name').fill(`E2E抽屉表-${Date.now().toString(36)}`)
  await drawer.getByRole('button', { name: '下一步' }).click()
  await drawer.locator('.field-row__name').first().fill('名称')
  await drawer.getByRole('button', { name: '下一步' }).click()
  await expect(drawer.locator('.summary__row', { hasText: '表名' })).toBeVisible()
  await drawer.getByRole('button', { name: '关闭' }).click()
  await expect(drawer).toHaveCount(0)
})

test('错误密码显示 toast 且停留在登录页', async ({ page }) => {
  await login(page, 'admin', 'wrong-password', false)
  await expect(page.getByText('用户名或密码错误')).toBeVisible()
  await expect(page).toHaveURL(/\/login/)
})

test('普通用户看不到受保护分类', async ({ page }) => {
  await login(page, state.userName, E2E_USER_PASSWORD)
  await expect(page).toHaveURL(/\/category\/root/)
  await expect(page.getByText(state.protectedName)).toHaveCount(0)
})

test('只读用户的文档不出现空更多菜单', async ({ page }) => {
  await login(page, state.userName, E2E_USER_PASSWORD)

  await page.goto(`/table/${state.tableId}`)
  await expect(page.getByText(state.tableName).first()).toBeVisible()
  await expect(page.getByRole('button', { name: '新增行' })).toHaveCount(0)
  await page.getByRole('button', { name: '更多' }).click()
  await expect(page.locator('[role="menu"]')).toContainText('导出含附件')

  await page.goto(`/document/${state.documentId}`)
  await expect(page.getByText(state.documentName).first()).toBeVisible()
  await expect(page.getByRole('button', { name: '更多' })).toHaveCount(0)
})

test('回收站页面可打开', async ({ page }) => {
  await login(page, 'admin', ADMIN_PASSWORD)
  await page.goto('/recycle-bin')
  await expect(page.getByRole('heading', { name: '回收站' })).toBeVisible()
})

test('用户页可按状态筛选', async ({ page }) => {
  await login(page, 'admin', ADMIN_PASSWORD)
  await page.goto('/admin/users')
  await expect(page.getByRole('heading', { name: '用户管理' })).toBeVisible()
  const disabledName = `e2edisabled${Date.now().toString(36)}`
  await page.getByRole('button', { name: '新建用户' }).click()
  const createDialog = page.getByRole('dialog', { name: '新建用户' })
  await createDialog.locator('input').fill(disabledName)
  await createDialog.getByRole('button', { name: '确定' }).click()
  const passwordDialog = page.getByRole('dialog', { name: '设置密码' })
  await passwordDialog.locator('input').fill('{{SECRET_9m4kd2xq}}')
  await passwordDialog.getByRole('button', { name: '确定' }).click()
  const row = page.locator('.user-row', { hasText: disabledName })
  await expect(row).toBeVisible()
  await row.getByRole('button', { name: '停用' }).click()

  await page.locator('[aria-label="用户状态"] button', { hasText: '停用' }).click()
  await expect(page.locator('.user-row', { hasText: disabledName })).toContainText('已停用')
})

test('用户组成员可用穿梭框编辑', async ({ page }) => {
  await login(page, 'admin', ADMIN_PASSWORD)
  await page.goto('/admin/groups')
  const groupName = `E2E组-${Date.now().toString(36)}`
  await page.getByRole('button', { name: '新建用户组' }).click()
  const nameDialog = page.getByRole('dialog', { name: '新建用户组' })
  await nameDialog.locator('input').fill(groupName)
  await nameDialog.getByRole('button', { name: '确定' }).click()

  const descDialog = page.getByRole('dialog', { name: '组说明' })
  await expect(descDialog).toBeVisible()
  await descDialog.locator('input').fill('E2E')
  await descDialog.getByRole('button', { name: '确定' }).click()

  await expect(page.getByText(groupName)).toBeVisible()
  await page.locator('.group-card', { hasText: groupName }).getByRole('button', { name: '成员' }).click()
  const dialog = page.getByRole('dialog', { name: '管理成员' })
  await expect(dialog).toBeVisible()
  await dialog.locator('[data-list="available"] [data-user]').first().click()
  await dialog.getByRole('button', { name: '保存' }).click()
  await expect(page.getByText('成员已更新')).toBeVisible()
})

test('管理员可审批访问申请', async ({ page, request }) => {
  const admin = await apiLogin(request, 'admin', ADMIN_PASSWORD)
  const applicant = await apiLogin(request, state.userName, E2E_USER_PASSWORD)
  const nodeId = state.requestNodeId
  const created = await request.post(`/api/nodes/${nodeId}/access-requests`, {
    headers: applicant.headers,
    data: { reason: 'E2E 审批流程验证' },
  })
  expect(created.status()).toBe(201)

  await login(page, 'admin', ADMIN_PASSWORD)
  await page.goto('/admin/requests')
  await expect(page.getByRole('heading', { name: '访问申请' })).toBeVisible()
  const card = page.locator('.request-card', { hasText: state.userName }).first()
  await expect(card).toBeVisible()
  await card.getByRole('button', { name: '批准' }).click()
  await expect(page.getByText('已批准')).toBeVisible()

  const visible = await request.get(`/api/nodes/${nodeId}`, {
    headers: applicant.headers,
  })
  expect(visible.status()).toBe(200)
  expect((await visible.json()).node.permission).toBe('view')
})
