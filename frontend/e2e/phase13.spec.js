import { expect, test } from '@playwright/test'
import { typeIntoEditor } from './helpers.js'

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
  const editor = page.locator(
    '[data-test="md-editor"] [contenteditable="true"][aria-label="正文"]',
  )
  await expect(editor).toBeVisible()
  return editor
}

test('编辑后点侧栏：留在本页时草稿与编辑态都保留', async ({ page }) => {
  await login(page)
  const editor = await openEditor(page)
  await typeIntoEditor(editor, '未保存草稿一')

  let dialogMessage = ''
  page.once('dialog', async (dialog) => {
    dialogMessage = dialog.message()
    await dialog.dismiss()
  })
  await page.locator('.side-tree').getByText(state.rootName, { exact: true }).click()

  await expect.poll(() => dialogMessage).toBe('有未保存的修改，确定离开？')
  await expect(page).toHaveURL(new RegExp(`/document/${state.documentId}`))
  await expect(editor).toContainText('未保存草稿一')
  await expect(page.getByRole('button', { name: '保存' })).toBeVisible()
})

test('编辑中切换版本：取消后版本不变且草稿保留', async ({ page }) => {
  await login(page)
  const editor = await openEditor(page)
  await typeIntoEditor(editor, '版本切换草稿')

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
  await expect(editor).toContainText('版本切换草稿')
  await expect(page.getByRole('button', { name: '保存' })).toBeVisible()
})

test('编辑后放弃修改离开：跳转成功且重新进入仍是旧内容', async ({ page }) => {
  await login(page)
  const editor = await openEditor(page)
  await typeIntoEditor(editor, '这份草稿应当被放弃')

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
  await typeIntoEditor(editor, '保存后的正文')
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

test.describe('导入错误报告下载', () => {
  test('校验失败后可从常驻错误条下载 xlsx 报告', async ({ page, request }) => {
    const { execFileSync } = await import('node:child_process')
    const { statSync } = await import('node:fs')
    const { resolve } = await import('node:path')
    const repoRoot = process.cwd().endsWith('frontend')
      ? resolve(process.cwd(), '..')
      : process.cwd()

    // 用 openpyxl 造一份含非法整数的 xlsx，确保后端走 400 + 错误报告分支
    const script = `
import io, sys
from openpyxl import Workbook
workbook = Workbook()
sheet = workbook.active
sheet.append(['姓名', '数量'])
sheet.append(['张三', 'abc'])
buffer = io.BytesIO()
workbook.save(buffer)
sys.stdout.buffer.write(buffer.getvalue())
`
    const xlsxBuffer = execFileSync(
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
      data: { parent_id: null, node_type: 'category', name: `E2E报告根-${suffix}` },
    })
    expect(parent.ok()).toBeTruthy()
    const parentId = (await parent.json()).node.id
    const table = await request.post('/api/tables', {
      headers,
      data: {
        parent_id: parentId,
        display_name: `E2E报告表-${suffix}`,
        fields: [
          { display_name: '姓名', field_type: 'text' },
          { display_name: '数量', field_type: 'int' },
        ],
      },
    })
    expect(table.ok()).toBeTruthy()
    const tableId = (await table.json()).table.id

    await login(page)
    await page.goto(`/table/${tableId}`)
    await page.getByRole('button', { name: '更多' }).click()
    await page.locator('.table-view__menu-upload input[type="file"]').setInputFiles({
      name: '错误示例.xlsx',
      mimeType: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
      buffer: xlsxBuffer,
    })

    const errorBar = page.locator('[data-test="import-error"]')
    await expect(errorBar).toBeVisible()
    const downloadButton = errorBar.getByRole('button', { name: '下载错误报告' })
    await expect(downloadButton).toBeVisible()

    const downloadPromise = page.waitForEvent('download')
    await downloadButton.click()
    const download = await downloadPromise
    expect(download.suggestedFilename()).toMatch(/导入错误_.*\.xlsx$/)
    const downloadPath = await download.path()
    expect(downloadPath).toBeTruthy()
    expect(statSync(downloadPath).size).toBeGreaterThan(0)
  })
})

test.describe('批量上传文档', () => {
  // 通过 API 建一个空分类，返回主键与唯一后缀，避免与其它用例重名
  async function createCategory(request, label) {
    const suffix = `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`
    const admin = await request.post('/api/auth/login', {
      data: { username: 'admin', password: ADMIN_PASSWORD },
    })
    expect(admin.ok()).toBeTruthy()
    const headers = { Authorization: `Bearer ${(await admin.json()).access_token}` }
    const response = await request.post('/api/nodes', {
      headers,
      data: {
        parent_id: null,
        node_type: 'category',
        name: `E2E批量-${label}-${suffix}`,
      },
    })
    expect(response.ok()).toBeTruthy()
    return { id: (await response.json()).node.id, suffix }
  }

  // 构造 setInputFiles 需要的文件描述
  function filePayload(name) {
    const extension = name.slice(name.lastIndexOf('.') + 1).toLowerCase()
    const mimeType = extension === 'md'
      ? 'text/markdown'
      : extension === 'txt' ? 'text/plain' : 'application/octet-stream'
    return { name, mimeType, buffer: Buffer.from(`批量内容 ${name}`, 'utf-8') }
  }

  test('多选 3 个文件时显示进度并创建 3 条文档', async ({ page, request }) => {
    const category = await createCategory(request, '三件')
    const names = [
      `E2E批量甲-${category.suffix}.txt`,
      `E2E批量乙-${category.suffix}.md`,
      `E2E批量丙-${category.suffix}.txt`,
    ]

    await login(page)
    // 放慢创建请求，保证串行进度条在 E2E 中可稳定观察
    await page.route('**/api/documents', async (route) => {
      if (route.request().method() === 'POST') {
        await new Promise((resolve) => setTimeout(resolve, 300))
      }
      await route.continue()
    })
    await page.goto(`/category/${category.id}`)

    await page.locator('[data-test="upload-input"]').setInputFiles(names.map(filePayload))

    const progress = page.locator('[data-test="upload-progress"]')
    await expect(progress).toContainText(/正在上传 \d\/3/)

    const titles = names.map((name) => name.replace(/\.[^.]+$/, ''))
    await expect(page.locator('.content-card')).toHaveCount(3, { timeout: 15000 })
    for (const title of titles) {
      await expect(page.locator('.content-card__name', { hasText: title })).toHaveCount(1)
    }
    // 多文件完成后停留在分类页，不跳转到某一份文档
    await expect(page).toHaveURL(new RegExp(`/category/${category.id}`))
  })

  test('含非法扩展名时 2 成功 1 失败并提示不会回滚', async ({ page, request }) => {
    const category = await createCategory(request, '混合')
    const names = [
      `E2E批量正常甲-${category.suffix}.txt`,
      `E2E批量非法-${category.suffix}.exe`,
      `E2E批量正常乙-${category.suffix}.md`,
    ]

    await login(page)
    await page.goto(`/category/${category.id}`)
    await page.locator('[data-test="upload-input"]').setInputFiles(names.map(filePayload))

    await expect(page.locator('.content-card')).toHaveCount(2, { timeout: 15000 })
    await expect(page.locator('.content-card', { hasText: '批量非法-' })).toHaveCount(0)
    await expect(page.getByText('成功 2 个，失败 1 个')).toBeVisible()
    await expect(page.getByText('已成功 2 个不会回滚')).toBeVisible()
  })
})

test.describe('拖拽上传', () => {
  /**
   * 用 API 登录并返回鉴权头，供造数使用。
   *
   * @param {object} request Playwright request 上下文
   * @returns {Promise<object>} 请求头
   */
  async function apiHeaders(request) {
    const response = await request.post('/api/auth/login', {
      data: { username: 'admin', password: ADMIN_PASSWORD },
    })
    expect(response.ok()).toBeTruthy()
    return { Authorization: `Bearer ${(await response.json()).access_token}` }
  }

  /**
   * 造一个空分类，返回主键与唯一后缀。
   *
   * @param {object} request Playwright request 上下文
   * @param {string} label 分类标签
   * @returns {Promise<{id: number, suffix: string, headers: object}>} 分类信息
   */
  async function createCategory(request, label) {
    const suffix = `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`
    const headers = await apiHeaders(request)
    const response = await request.post('/api/nodes', {
      headers,
      data: {
        parent_id: null,
        node_type: 'category',
        name: `E2E拖拽-${label}-${suffix}`,
      },
    })
    expect(response.ok()).toBeTruthy()
    return { id: (await response.json()).node.id, suffix, headers }
  }

  /**
   * 造一份只有 v1 的 md 文档，作为拖拽新版本的落点。
   *
   * @param {object} request Playwright request 上下文
   * @param {string} label 文档标签
   * @returns {Promise<{id: number, title: string}>} 文档信息
   */
  async function createMdDocument(request, label) {
    const category = await createCategory(request, label)
    const title = `E2E拖拽文档-${category.suffix}`
    const response = await request.post('/api/documents', {
      headers: category.headers,
      multipart: {
        parent_id: String(category.id),
        title,
        file: {
          name: 'drop-source.md',
          mimeType: 'text/markdown',
          buffer: Buffer.from('# 原版本\n\n原始正文', 'utf-8'),
        },
      },
    })
    expect(response.ok()).toBeTruthy()
    return { id: (await response.json()).document.id, title }
  }

  /**
   * 在浏览器内构造 DataTransfer 并派发 drag 事件，不模拟鼠标轨迹。
   *
   * @param {object} page Playwright page
   * @param {string} selector drop 目标选择器
   * @param {Array<{name: string, type: string, content: string}>} files 文件描述
   * @param {string} type 事件类型（dragover 或 drop）
   * @returns {Promise<void>}
   */
  async function dispatchDrag(page, selector, files, type) {
    await page.evaluate(({ selector, files, type }) => {
      const dataTransfer = new DataTransfer()
      for (const file of files) {
        dataTransfer.items.add(new File([file.content], file.name, { type: file.type }))
      }
      const target = document.querySelector(selector)
      if (!target) throw new Error(`未找到拖拽目标：${selector}`)
      target.dispatchEvent(new DragEvent(type, {
        dataTransfer,
        bubbles: true,
        cancelable: true,
      }))
    }, { selector, files, type })
  }

  test('拖同名 md 到文档条目生成新版本并显示高亮提示', async ({ page, request }) => {
    const document = await createMdDocument(request, '新一轮')
    await login(page)
    await page.goto(`/document/${document.id}`)
    await expect(page.locator('.timeline__item')).toHaveCount(1)

    const files = [{
      name: '新版本.md',
      type: 'text/markdown',
      content: '# 新版本\n\n拖拽上传正文',
    }]
    await dispatchDrag(page, '.document__body', files, 'dragover')
    await expect(page.locator('[data-test="version-drop-hint"]')).toBeVisible()
    await expect(page.locator('.document__body')).toHaveClass(/is-drop-active/)

    await dispatchDrag(page, '.document__body', files, 'drop')
    await expect(page.locator('.timeline__item')).toHaveCount(2, { timeout: 15000 })
    await expect(page.locator('.timeline__item', { hasText: 'v2' })).toHaveCount(1)
  })

  test('拖 txt 到 md 文档提示扩展名不一致且版本数不变', async ({ page, request }) => {
    const document = await createMdDocument(request, '类型不符')
    await login(page)
    await page.goto(`/document/${document.id}`)
    await expect(page.locator('.timeline__item')).toHaveCount(1)

    await dispatchDrag(page, '.document__body', [{
      name: '类型不符.txt',
      type: 'text/plain',
      content: '纯文本',
    }], 'drop')

    await expect(page.getByText('新版本必须与原文件类型一致（.md）')).toBeVisible()
    await expect(page.locator('.timeline__item')).toHaveCount(1)
  })

  test('拖 2 个文件到分类批量创建 2 条文档', async ({ page, request }) => {
    const category = await createCategory(request, '批量拖拽')
    await login(page)
    await page.goto(`/category/${category.id}`)
    await expect(page.locator('.content-card')).toHaveCount(0)

    const files = [
      { name: `E2E拖拽甲-${category.suffix}.txt`, type: 'text/plain', content: '甲' },
      { name: `E2E拖拽乙-${category.suffix}.md`, type: 'text/markdown', content: '# 乙' },
    ]
    await dispatchDrag(page, '.category', files, 'dragover')
    await expect(page.locator('[data-test="category-drop-hint"]')).toBeVisible()
    await expect(page.locator('.category')).toHaveClass(/is-drop-active/)

    await dispatchDrag(page, '.category', files, 'drop')
    await expect(page.locator('.content-card')).toHaveCount(2, { timeout: 15000 })
    await expect(page.locator('.content-card', { hasText: `E2E拖拽甲-${category.suffix}` }))
      .toHaveCount(1)
    await expect(page.locator('.content-card', { hasText: `E2E拖拽乙-${category.suffix}` }))
      .toHaveCount(1)
  })

  test('多文件拖到文档条目提示一次只能上传一个且版本数不变', async ({ page, request }) => {
    const document = await createMdDocument(request, '多文件')
    await login(page)
    await page.goto(`/document/${document.id}`)
    await expect(page.locator('.timeline__item')).toHaveCount(1)

    await dispatchDrag(page, '.document__body', [
      { name: '甲.md', type: 'text/markdown', content: '甲' },
      { name: '乙.md', type: 'text/markdown', content: '乙' },
    ], 'drop')

    await expect(page.getByText('一次只能上传一个新版本')).toBeVisible()
    await expect(page.locator('.timeline__item')).toHaveCount(1)
  })
})
