// @vitest-environment jsdom
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import DocumentView from '../src/views/DocumentView.vue'

const {
  toast, refresh, load, uploadVersion, previewBlob,
} = vi.hoisted(() => ({
  toast: vi.fn(),
  refresh: vi.fn(),
  load: vi.fn(),
  uploadVersion: vi.fn(),
  previewBlob: vi.fn(),
}))

vi.mock('vue-router', () => ({
  useRoute: () => ({ params: { documentId: '9' } }),
  useRouter: () => ({ push: vi.fn() }),
}))

vi.mock('../src/api/documents', () => ({
  documentsApi: {
    uploadVersion,
    previewBlob,
    get: vi.fn(),
    update: vi.fn(),
    remove: vi.fn(),
    rollback: vi.fn(),
    saveContent: vi.fn(),
    downloadBlob: vi.fn(),
  },
}))

vi.mock('../src/api/client', () => ({
  errorMessage: (error, fallback = '操作失败') => (
    error?.response?.data?.error || fallback
  ),
  saveBlob: vi.fn(),
}))

vi.mock('../src/store/document', () => ({
  useDocumentStore: () => ({
    document: {
      id: 9,
      title: '拖拽测试',
      permission: 'edit',
      is_pdf: false,
      versions: [{ id: 3, version_no: 3, filename: 'draft.md' }],
      current_version: { id: 3, filename: 'draft.md' },
    },
    selectedVersionId: 3,
    content: '',
    loading: false,
    load,
  }),
}))

vi.mock('../src/store/tree', () => ({
  useTreeStore: () => ({ refresh }),
}))

vi.mock('../src/store/ui', () => ({
  useUiStore: () => ({ toast, confirm: vi.fn(), prompt: vi.fn() }),
}))

/**
 * 挂载文档页，阅读器与时间线用桩替代以聚焦拖拽上传逻辑。
 *
 * @returns {Promise<object>} Vue Test Utils 包装器
 */
async function mountDocument() {
  const wrapper = mount(DocumentView, {
    props: { documentId: '9' },
    global: {
      stubs: {
        DocumentReader: true,
        VersionTimeline: true,
      },
    },
  })
  await flushPromises()
  return wrapper
}

/**
 * 构造一个可被 drop 处理器消费的拖拽事件对象。
 *
 * @param {string[]} names 文件名列表
 * @returns {object} 最小可用的 drop 事件
 */
function dropEvent(names) {
  return {
    preventDefault: vi.fn(),
    dataTransfer: {
      files: names.map((name) => new File([`content-${name}`], name, { type: 'text/plain' })),
    },
  }
}

describe('文档条目拖拽上传新版本', () => {
  beforeEach(() => {
    toast.mockReset()
    refresh.mockReset()
    load.mockReset()
    uploadVersion.mockReset()
    previewBlob.mockReset()
    load.mockResolvedValue(undefined)
    refresh.mockResolvedValue(undefined)
    previewBlob.mockRejectedValue(new Error('no preview'))
    uploadVersion.mockResolvedValue({ data: { version: { id: 4 } } })
  })

  it('同扩展名判断忽略大小写，无扩展名视为不匹配', async () => {
    const wrapper = await mountDocument()

    expect(wrapper.vm.sameExtension('新版本.MD', 'draft.md')).toBe(true)
    expect(wrapper.vm.sameExtension('新版本.txt', 'draft.md')).toBe(false)
    expect(wrapper.vm.sameExtension('无扩展名', 'draft.md')).toBe(false)
    wrapper.unmount()
  })

  it('扩展名不一致时提示动态后缀且不生成版本', async () => {
    const wrapper = await mountDocument()

    await wrapper.vm.onVersionDrop(dropEvent(['错误.txt']))

    expect(toast).toHaveBeenCalledWith('新版本必须与原文件类型一致（.md）', 'error')
    expect(uploadVersion).not.toHaveBeenCalled()
    expect(load).toHaveBeenCalledTimes(1)
    wrapper.unmount()
  })

  it('多文件拖拽提示一次只能上传一个且不生成版本', async () => {
    const wrapper = await mountDocument()

    await wrapper.vm.onVersionDrop(dropEvent(['甲.md', '乙.md']))

    expect(toast).toHaveBeenCalledWith('一次只能上传一个新版本', 'error')
    expect(uploadVersion).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('单文件且扩展名一致时上传并刷新文档与树', async () => {
    const wrapper = await mountDocument()

    await wrapper.vm.onVersionDrop(dropEvent(['新版本.md']))

    expect(uploadVersion).toHaveBeenCalledTimes(1)
    expect(uploadVersion.mock.calls[0][0]).toBe('9')
    expect(load).toHaveBeenCalledTimes(2)
    expect(refresh).toHaveBeenCalledTimes(1)
    wrapper.unmount()
  })
})
