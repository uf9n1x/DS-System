// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { reactive } from 'vue'

const {
  rawState, toast, refresh, documentsApi,
} = vi.hoisted(() => {
  const storeState = {
    document: null,
    selectedVersionId: null,
    content: '',
    loading: false,
    load: vi.fn(),
    selectVersion: vi.fn(),
  }
  return {
    rawState: storeState,
    toast: vi.fn(),
    refresh: vi.fn(),
    documentsApi: {
      resignImages: vi.fn(),
      previewBlob: vi.fn(),
      saveContent: vi.fn(),
      uploadVersion: vi.fn(),
      downloadBlob: vi.fn(),
      rollback: vi.fn(),
      update: vi.fn(),
      remove: vi.fn(),
    },
  }
})

// DocumentView 依赖 Pinia 的响应式状态，测试用 reactive 复刻，保证 watch/computed 生效
const state = reactive(rawState)

vi.mock('vue-router', () => ({
  useRoute: () => ({ params: { documentId: '9' } }),
  useRouter: () => ({ push: vi.fn() }),
}))

vi.mock('../src/api/documents', () => ({ documentsApi }))

vi.mock('../src/api/client', () => ({
  errorMessage: (error, fallback = '操作失败') => (
    error?.response?.data?.error || fallback
  ),
  saveBlob: vi.fn(),
}))

vi.mock('../src/store/document', () => ({
  useDocumentStore: () => state,
}))

vi.mock('../src/store/tree', () => ({
  useTreeStore: () => ({ refresh }),
}))

vi.mock('../src/store/ui', () => ({
  useUiStore: () => ({ toast, confirm: vi.fn(), prompt: vi.fn() }),
}))

const DocumentView = (await import('../src/views/DocumentView.vue')).default
const mountedWrappers = []

const OLD_SIG = 'a'.repeat(64)
const NEW_SIG = 'b'.repeat(64)
const OTHER_SIG = 'c'.repeat(64)
const OLD_URL = `/api/documents/9/images/a.png?exp=1&sig=${OLD_SIG}`
const NEW_URL = `/api/documents/9/images/a.png?exp=2&sig=${NEW_SIG}`
const DOC10_OLD_URL = `/api/documents/10/images/b.png?exp=1&sig=${OLD_SIG}`
const DOC10_NEW_URL = `/api/documents/10/images/b.png?exp=2&sig=${OTHER_SIG}`
const DOC10_SAME_NAME_URL = `/api/documents/10/images/a.png?exp=1&sig=${OLD_SIG}`

/**
 * 构造文档详情对象。
 *
 * @param {number} id 文档 ID
 * @param {number} versionId 当前版本 ID
 * @param {string} filename 当前文件名
 * @param {string} content 当前正文
 * @returns {object} 文档详情
 */
function makeDocument(id, versionId, filename, content) {
  return {
    id,
    title: `文档${id}`,
    permission: 'edit',
    can_preview: true,
    can_edit_text: true,
    current_version: {
      id: versionId,
      filename,
      content_text: content,
    },
    versions: [{ id: versionId, filename }],
  }
}

/**
 * 创建可手动 resolve 的 Promise。
 *
 * @returns {{promise: Promise, resolve: Function}} 延迟对象
 */
function deferred() {
  let resolve
  const promise = new Promise((done) => {
    resolve = done
  })
  return { promise, resolve }
}

/**
 * 挂载文档页；默认桩掉版本时间线，阅读器按用例决定是否桩掉。
 *
 * @param {object} options 挂载选项
 * @returns {object} Vue Test Utils 包装器
 */
function mountView(options = {}) {
  const wrapper = mount(DocumentView, {
    props: { documentId: options.documentId || '9' },
    global: {
      stubs: {
        VersionTimeline: true,
        ...(options.stubReader ? { DocumentReader: true } : {}),
      },
    },
  })
  mountedWrappers.push(wrapper)
  return wrapper
}

describe('DocumentView 图片签名刷新', () => {
  afterEach(() => {
    mountedWrappers.splice(0).forEach((wrapper) => wrapper.unmount())
  })

  beforeEach(() => {
    vi.clearAllMocks()
    URL.createObjectURL = vi.fn(() => 'blob:preview')
    URL.revokeObjectURL = vi.fn()
    state.document = makeDocument(9, 3, 'note.md', `![图](${OLD_URL})`)
    state.selectedVersionId = 3
    state.content = `![图](${OLD_URL})`
    state.loading = false
    state.load.mockImplementation(async (id) => {
      state.loading = true
      if (String(id) === '10') {
        const content = `![另一图](${DOC10_OLD_URL})`
        state.document = makeDocument(10, 5, 'other.md', content)
        state.selectedVersionId = 5
        state.content = content
      }
      state.loading = false
    })
    documentsApi.previewBlob.mockRejectedValue(new Error('no preview'))
    documentsApi.resignImages.mockResolvedValue({ data: { images: [] } })
  })

  it('换签替换正文图片但跳过 fenced code 与行内代码', async () => {
    state.content = [
      `![图](${OLD_URL})`,
      '',
      '```md',
      `![示例](${OLD_URL})`,
      '```',
      '',
      `行内 \`${OLD_URL}\` 示例`,
    ].join('\n')
    documentsApi.resignImages.mockResolvedValue({
      data: { images: [{ name: 'a.png', url: NEW_URL }] },
    })

    mountView()
    await flushPromises()

    expect(state.content).toContain(`![图](${NEW_URL})`)
    expect(state.content).toContain(`![示例](${OLD_URL})`)
    expect(state.content).toContain(`行内 \`${OLD_URL}\` 示例`)
    expect(documentsApi.saveContent).not.toHaveBeenCalled()
  })

  it('只读用户也会换签并替换展示内容', async () => {
    state.document = {
      ...makeDocument(9, 3, 'note.md', `![图](${OLD_URL})`),
      permission: 'view',
      can_edit_text: false,
    }
    documentsApi.resignImages.mockResolvedValue({
      data: { images: [{ name: 'a.png', url: NEW_URL }] },
    })

    mountView()
    await flushPromises()

    expect(documentsApi.resignImages).toHaveBeenCalledWith('9')
    expect(state.content).toBe(`![图](${NEW_URL})`)
    expect(documentsApi.saveContent).not.toHaveBeenCalled()
  })

  it('历史版本只读，不调用换签接口', async () => {
    state.selectedVersionId = 2

    mountView()
    await flushPromises()

    expect(documentsApi.resignImages).not.toHaveBeenCalled()
  })

  it('只替换当前文档的图片，跨文档同名文件保持原样', async () => {
    state.content = [
      `![当前](${OLD_URL})`,
      `![其它](${DOC10_SAME_NAME_URL})`,
    ].join('\n')
    documentsApi.resignImages.mockResolvedValue({
      data: { images: [{ name: 'a.png', url: NEW_URL }] },
    })

    mountView()
    await flushPromises()

    expect(state.content).toContain(`![当前](${NEW_URL})`)
    expect(state.content).toContain(`![其它](${DOC10_SAME_NAME_URL})`)
    expect(state.content).not.toContain(
      `![其它](${NEW_URL})`,
    )
  })

  it('换签返回前切换版本时丢弃旧响应', async () => {
    const pending = deferred()
    const original = state.content
    documentsApi.resignImages.mockReturnValue(pending.promise)
    const wrapper = mountView({ stubReader: true })
    await flushPromises()

    expect(wrapper.find('.document__body').exists()).toBe(false)
    state.selectedVersionId = 4
    pending.resolve({ data: { images: [{ name: 'a.png', url: NEW_URL }] } })
    await flushPromises()

    expect(state.content).toBe(original)
    expect(wrapper.find('.document__body').exists()).toBe(true)
  })

  it('换签返回前切换文档时丢弃旧响应与旧代次', async () => {
    const pending = deferred()
    documentsApi.resignImages.mockImplementation((id) => (
      String(id) === '9'
        ? pending.promise
        : Promise.resolve({ data: { images: [{ name: 'b.png', url: DOC10_NEW_URL }] } })
    ))
    const wrapper = mountView({ stubReader: true })
    await flushPromises()

    await wrapper.setProps({ documentId: '10' })
    wrapper.vm.load()
    await flushPromises()
    expect(state.content).toBe(`![另一图](${DOC10_NEW_URL})`)

    pending.resolve({ data: { images: [{ name: 'a.png', url: NEW_URL }] } })
    await flushPromises()

    expect(state.content).toBe(`![另一图](${DOC10_NEW_URL})`)
    expect(state.content).not.toContain(NEW_URL)
  })

  it('换签完成前不渲染编辑入口', async () => {
    const pending = deferred()
    documentsApi.resignImages.mockReturnValue(pending.promise)
    const wrapper = mountView()
    await flushPromises()

    expect(wrapper.find('[data-action="edit"]').exists()).toBe(false)

    pending.resolve({ data: { images: [] } })
    await flushPromises()
    expect(wrapper.find('[data-action="edit"]').exists()).toBe(true)
  })

  it('快速切换版本时丢弃旧预览响应且不覆盖新 URL', async () => {
    state.document = makeDocument(9, 3, 'a.png', '')
    state.document.versions = [
      { id: 3, filename: 'a.png' },
      { id: 4, filename: 'a.png' },
    ]
    const first = deferred()
    const second = deferred()
    documentsApi.previewBlob.mockImplementation((documentId, versionId) => (
      Number(versionId) === 3 ? first.promise : second.promise
    ))
    URL.createObjectURL
      .mockReturnValueOnce('blob:new')
      .mockReturnValueOnce('blob:old')

    const wrapper = mountView()
    await flushPromises()

    state.selectedVersionId = 4
    await flushPromises()
    second.resolve(new Blob(['new']))
    await flushPromises()
    first.resolve(new Blob(['old']))
    await flushPromises()

    expect(URL.createObjectURL).toHaveBeenCalledTimes(1)
    expect(wrapper.get('.reader__media img').attributes('src')).toBe('blob:new')
    expect(URL.revokeObjectURL).not.toHaveBeenCalledWith('blob:new')
  })
})
