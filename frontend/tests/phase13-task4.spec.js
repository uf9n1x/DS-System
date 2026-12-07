// @vitest-environment jsdom
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import CategoryView from '../src/views/CategoryView.vue'

const { toast, prompt, push, create, detail, children, refresh } = vi.hoisted(() => ({
  toast: vi.fn(),
  prompt: vi.fn(),
  push: vi.fn(),
  create: vi.fn(),
  detail: vi.fn(),
  children: vi.fn(),
  refresh: vi.fn(),
}))

vi.mock('vue-router', () => ({
  useRoute: () => ({ params: { nodeId: '7' } }),
  useRouter: () => ({ push }),
}))

vi.mock('../src/api/nodes', () => ({
  nodesApi: { detail, children, create: vi.fn(), update: vi.fn(), remove: vi.fn() },
}))

vi.mock('../src/api/tables', () => ({
  tablesApi: { importPreview: vi.fn(), create: vi.fn(), importNew: vi.fn() },
}))

vi.mock('../src/api/documents', () => ({
  documentsApi: { create },
}))

vi.mock('../src/api/client', () => ({
  // 与真实实现一致：优先取后端 error 字段，否则回退默认文案
  errorMessage: (error, fallback = '操作失败') => (
    error?.response?.data?.error || fallback
  ),
}))

vi.mock('../src/store/tree', () => ({
  useTreeStore: () => ({ tree: [], load: vi.fn(), refresh }),
}))

vi.mock('../src/store/ui', () => ({
  useUiStore: () => ({ toast, prompt, confirm: vi.fn() }),
}))

vi.mock('../src/store/auth', () => ({
  useAuthStore: () => ({ user: { role: 'admin' } }),
}))

/**
 * 挂载分类页并等待初始加载完成，重组件用桩替代以聚焦上传逻辑。
 *
 * @returns {Promise<object>} Vue Test Utils 包装器
 */
async function mountCategory() {
  const wrapper = mount(CategoryView, {
    global: {
      stubs: {
        ContentCard: true,
        EmptyState: true,
        SegmentedControl: true,
        TableWizardDrawer: true,
        AclPanel: true,
      },
    },
  })
  await flushPromises()
  return wrapper
}

/**
 * 构造一个内存文件，避免依赖真实磁盘。
 *
 * @param {string} name 文件名
 * @returns {File} 浏览器 File 对象
 */
function makeFile(name) {
  return new File([`content-${name}`], name, { type: 'text/plain' })
}

describe('批量上传文档', () => {
  beforeEach(() => {
    toast.mockReset()
    prompt.mockReset()
    push.mockReset()
    create.mockReset()
    detail.mockReset()
    children.mockReset()
    refresh.mockReset()
    detail.mockResolvedValue({
      data: {
        node: { id: 7, name: '批量分类', node_type: 'category', permission: 'manage' },
      },
    })
    children.mockResolvedValue({ data: { children: [] } })
    refresh.mockResolvedValue(undefined)
  })

  it('部分失败时继续上传并汇总成功数且注明不回滚', async () => {
    create
      .mockResolvedValueOnce({ data: { document: { id: 101 } } })
      .mockRejectedValueOnce({ response: { data: { error: '服务器错误' } } })
      .mockResolvedValueOnce({ data: { document: { id: 103 } } })
    const wrapper = await mountCategory()

    const result = await wrapper.vm.uploadFiles([
      makeFile('甲.txt'),
      makeFile('乙.md'),
      makeFile('丙.txt'),
    ])

    expect(create).toHaveBeenCalledTimes(3)
    expect(create.mock.calls.map((call) => call[1])).toEqual(['甲', '乙', '丙'])
    expect(result.ok).toHaveLength(2)
    expect(result.failed).toEqual([{ name: '乙.md', reason: '服务器错误' }])

    const summary = toast.mock.calls.at(-1)[0]
    expect(summary).toContain('成功 2 个，失败 1 个')
    expect(summary).toContain('已成功 2 个不会回滚')
    expect(refresh).toHaveBeenCalled()
    wrapper.unmount()
  })

  it('白名单外扩展名直接记失败且不发请求', async () => {
    create.mockResolvedValueOnce({ data: { document: { id: 201 } } })
    const wrapper = await mountCategory()

    const result = await wrapper.vm.uploadFiles([
      makeFile('正常.txt'),
      makeFile('危险.exe'),
    ])

    expect(create).toHaveBeenCalledTimes(1)
    expect(result.ok).toHaveLength(1)
    expect(result.failed).toHaveLength(1)
    expect(result.failed[0].name).toBe('危险.exe')
    expect(result.failed[0].reason).toContain('白名单')
    expect(toast.mock.calls.at(-1)[0]).toContain('失败 1 个')
    wrapper.unmount()
  })
})
