import { expect, test } from '@playwright/test'

const ADMIN_PASSWORD = process.env.DS_ADMIN_PASSWORD

test.skip(!ADMIN_PASSWORD, '需要设置 DS_ADMIN_PASSWORD 才能运行 E2E')

const state = {
  rootId: null,
  rootName: '',
  documentId: null,
  documentTitle: '',
}

// 页面登录：等待进入分类根目录，后续用例复用同一浏览器上下文
async function login(page) {
  await page.goto('/login')
  await page.getByLabel('用户名').fill('admin')
  await page.getByLabel('密码').fill(ADMIN_PASSWORD)
  await page.getByRole('button', { name: '登录' }).click()
  await page.waitForURL(/\/(category\/root|change-password)/)
}

// 通过 API 造一份 md 文档并再保存一版，得到 v1/v2 两个版本
test.beforeAll(async ({ request }) => {
  const suffix = Date.now().toString(36)
  const loginResponse = await request.post('/api/auth/login', {
    data: { username: 'admin', password: ADMIN_PASSWORD },
  })
  expect(loginResponse.ok()).toBeTruthy()
  const headers = {
    Authorization: `Bearer ${(await loginResponse.json()).access_token}`,
  }

  state.rootName = `E2E未保存根-${suffix}`
  const root = await request.post('/api/nodes', {
    headers,
    data: { parent_id: null, node_type: 'category', name: state.rootName },
  })
  expect(root.ok()).toBeTruthy()
  state.rootId = (await root.json()).node.id

  state.documentTitle = `E2E未保存文档-${suffix}`
  const document = await request.post('/api/documents', {
    headers,
    multipart: {
      parent_id: String(state.rootId),
      title: state.documentTitle,
      file: {
        name: 'draft.md',
        mimeType: 'text/markdown',
        buffer: Buffer.from('# 第一版\n\n第一版正文', 'utf-8'),
      },
    },
  })
  expect(document.ok()).toBeTruthy()
  state.documentId = (await document.json()).document.id

  const saved = await request.put(`/api/documents/${state.documentId}/content`, {
    headers,
    data: { content: '第二版正文' },
  })
  expect(saved.ok()).toBeTruthy()
})

// 打开文档并进入编辑态，返回正文输入框
async function openEditor(page) {
  await page.goto(`/document/${state.documentId}`)
  await expect(page.locator('.timeline__item.is-current .timeline__no')).not.toHaveText('v1')
  await page.getByRole('button', { name: '编辑' }).click()
  const editor = page.locator('textarea[aria-label="正文"]')
  await expect(editor).toBeVisible()
  return editor
}

test('编辑后点侧栏：留在本页时草稿与编辑态都保留', async ({ page }) => {
  await login(page)
  const editor = await openEditor(page)
  await editor.fill('未保存草稿一')

  let dialogMessage = ''
  page.once('dialog', async (dialog) => {
    dialogMessage = dialog.message()
    await dialog.dismiss()
  })
  await page.locator('.side-tree').getByText(state.rootName, { exact: true }).click()

  await expect.poll(() => dialogMessage).toBe('有未保存的修改，确定离开？')
  await expect(page).toHaveURL(new RegExp(`/document/${state.documentId}`))
  await expect(editor).toHaveValue('未保存草稿一')
  await expect(page.getByRole('button', { name: '保存' })).toBeVisible()
})

test('编辑中切换版本：取消后版本不变且草稿保留', async ({ page }) => {
  await login(page)
  const editor = await openEditor(page)
  await editor.fill('版本切换草稿')

  const selectedBefore = await page
    .locator('.timeline__item.is-selected .timeline__no')
    .innerText()
  await page.locator('.timeline__item', { hasText: 'v1' }).locator('.timeline__main').click()

  const dialog = page.getByRole('dialog', { name: '未保存的修改' })
  await expect(dialog).toBeVisible()
  await dialog.getByRole('button', { name: '留在本页' }).click()
  await expect(dialog).toHaveCount(0)

  await expect(page.locator('.timeline__item.is-selected .timeline__no')).toHaveText(
    selectedBefore,
  )
  await expect(editor).toHaveValue('版本切换草稿')
  await expect(page.getByRole('button', { name: '保存' })).toBeVisible()
})

test('编辑后放弃修改离开：跳转成功且重新进入仍是旧内容', async ({ page }) => {
  await login(page)
  const editor = await openEditor(page)
  await editor.fill('这份草稿应当被放弃')

  let dialogMessage = ''
  page.once('dialog', async (dialog) => {
    dialogMessage = dialog.message()
    await dialog.accept()
  })
  await page.locator('.side-tree').getByText(state.rootName, { exact: true }).click()
  await expect.poll(() => dialogMessage).toBe('有未保存的修改，确定离开？')
  await expect(page).toHaveURL(new RegExp(`/category/${state.rootId}`))

  await page.goto(`/document/${state.documentId}`)
  await expect(page.locator('.reader__prose')).toContainText('第二版正文')
  await expect(page.locator('.reader__prose')).not.toContainText('这份草稿应当被放弃')
})

test('保存成功后离开不再弹出确认', async ({ page }) => {
  await login(page)
  const editor = await openEditor(page)
  await editor.fill('保存后的正文')
  const saveRequest = page.waitForRequest((request) => (
    request.method() === 'PUT' && request.url().includes(`/api/documents/${state.documentId}/content`)
  ))
  await page.getByRole('button', { name: '保存' }).click()
  expect((await saveRequest).postDataJSON().content).toBe('保存后的正文')
  await expect(page.getByText('已保存为新版本')).toBeVisible()
  await expect(page.locator('.reader__prose')).toContainText('保存后的正文')

  let dialogCount = 0
  page.on('dialog', async (dialog) => {
    dialogCount += 1
    await dialog.dismiss()
  })
  await page.locator('.side-tree').getByText(state.rootName, { exact: true }).click()
  await expect(page).toHaveURL(new RegExp(`/category/${state.rootId}`))
  expect(dialogCount).toBe(0)
})
