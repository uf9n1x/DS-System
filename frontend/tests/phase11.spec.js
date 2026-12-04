// @vitest-environment jsdom
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import CategoryView from '../src/views/CategoryView.vue'
import DocumentView from '../src/views/DocumentView.vue'
import TableDesigner from '../src/views/TableDesigner.vue'
import AdminUsersView from '../src/views/AdminUsersView.vue'
import RecycleBinView from '../src/views/RecycleBinView.vue'

const push = vi.fn()
const replace = vi.fn()
const toast = vi.fn()

vi.mock('vue-router', () => ({
  useRoute: () => ({ params: { nodeId: 'root' } }),
  useRouter: () => ({ push, replace }),
}))

vi.mock('../src/api/nodes', () => ({
  nodesApi: {
    detail: vi.fn(),
    children: vi.fn(),
    create: vi.fn(),
    update: vi.fn(),
    remove: vi.fn(),
    requestAccess: vi.fn(),
  },
}))

vi.mock('../src/api/tables', () => ({
  tablesApi: {
    importPreview: vi.fn(),
    create: vi.fn(),
    importNew: vi.fn(),
    get: vi.fn(),
    update: vi.fn(),
  },
}))

vi.mock('../src/api/documents', () => ({
  documentsApi: {
    create: vi.fn(),
    previewBlob: vi.fn(),
    uploadVersion: vi.fn(),
    downloadBlob: vi.fn(),
    saveContent: vi.fn(),
    rollback: vi.fn(),
    update: vi.fn(),
    remove: vi.fn(),
  },
}))

vi.mock('../src/api/admin', () => ({
  adminApi: {
    users: vi.fn().mockResolvedValue({ data: { users: [] } }),
    updateUser: vi.fn(),
    createUser: vi.fn(),
    recycleBin: vi.fn().mockResolvedValue({ data: { batches: [] } }),
    restore: vi.fn(),
    purge: vi.fn(),
  },
}))

vi.mock('../src/store/auth', () => ({
  useAuthStore: () => ({ user: { role: 'user' }, isAdmin: false }),
}))

vi.mock('../src/store/tree', () => ({
  useTreeStore: () => ({
    tree: [],
    load: vi.fn().mockResolvedValue(undefined),
    refresh: vi.fn().mockResolvedValue(undefined),
  }),
}))

vi.mock('../src/store/ui', () => ({
  useUiStore: () => ({
    toast,
    prompt: vi.fn(),
    confirm: vi.fn(),
  }),
}))

vi.mock('../src/store/table', () => ({
  useTableStore: () => ({
    meta: {
      permission: 'manage',
      version: 0,
      fields: [
        {
          id: 11,
          name: 'f_1',
          display_name: '数量',
          field_type: 'int',
          is_required: false,
          options: [],
        },
      ],
    },
    loadMeta: vi.fn().mockResolvedValue(undefined),
    loadRows: vi.fn().mockResolvedValue(undefined),
  }),
}))

vi.mock('../src/store/document', () => ({
  useDocumentStore: () => ({
    document: {
      permission: 'view',
      title: '说明',
      versions: [{ id: 1, version_no: 1, filename: 'a.txt' }],
      current_version: { id: 1, version_no: 1, filename: 'a.txt' },
    },
    content: '',
    loading: false,
    selectedVersionId: 1,
    load: vi.fn().mockResolvedValue(undefined),
    selectVersion: vi.fn(),
  }),
}))

describe('phase11 frontend fixes', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    push.mockReset()
    replace.mockReset()
    toast.mockReset()
  })

  it('root category hides create button for non-admin', async () => {
    const wrapper = mount(CategoryView, {
      global: { stubs: { AclPanel: true, TableWizardDrawer: true } },
    })
    await flushPromises()

    expect(wrapper.find('.category__actions').text()).not.toContain('新建分类')
  })

  it('readonly document hides upload version button', async () => {
    const wrapper = mount(DocumentView, {
      props: { documentId: '8' },
      global: {
        stubs: {
          DocumentReader: true,
          VersionTimeline: true,
        },
      },
    })
    await flushPromises()

    expect(wrapper.text()).not.toContain('新版本')
  })

  it('designer submits lossless type change', async () => {
    const { tablesApi } = await import('../src/api/tables')
    tablesApi.update.mockResolvedValue({ data: { table: {} } })
    const wrapper = mount(TableDesigner, { props: { tableId: '7' } })
    await flushPromises()

    const typeSelect = wrapper.get('#field-type')
    await typeSelect.setValue('decimal')
    await wrapper.get('.button--primary').trigger('click')
    await flushPromises()

    expect(tablesApi.update).toHaveBeenCalled()
    const payload = tablesApi.update.mock.calls[0][1]
    expect(payload.change_fields[0].field_type).toBe('decimal')
  })

  it('admin user row renders role text for desktop layout', async () => {
    // 只断言「DOM 中存在角色文本」，窄屏隐藏属于布局行为，
    // 由 e2e/ui-regression.spec.js 用真实浏览器 getComputedStyle 断言。
    const { adminApi } = await import('../src/api/admin')
    adminApi.users.mockResolvedValue({
      data: { users: [
        { id: 1, username: 'admin', role: 'admin', status: 'active', email: 'a@x' },
      ] },
    })
    const wrapper = mount(AdminUsersView)
    await flushPromises()

    const row = wrapper.get('.user-row')
    expect(row.text()).toContain('admin')
    expect(row.get('.user-row__role').text()).toBe('管理员')
    expect(row.get('.user-row__actions').isVisible()).toBe(true)
  })

  it('recycle bin renders one card per batch with two actions', async () => {
    // 旧断言 `find('.recycle__list').exists() === false` 恒真（列表非空时才渲染），
    // 已替换为「有批次时卡片与按钮必须真实存在」。
    const { adminApi } = await import('../src/api/admin')
    adminApi.recycleBin.mockResolvedValue({
      data: {
        batches: [
          { batch_id: 'b1', root_name: '已删根', node_count: 2, deleted_at: '2026-12-01T10:00:00' },
        ],
      },
    })
    const wrapper = mount(RecycleBinView)
    await flushPromises()

    const cards = wrapper.findAll('.batch-card')
    expect(cards).toHaveLength(1)
    expect(cards[0].text()).toContain('已删根')
    expect(cards[0].findAll('button')).toHaveLength(2)
  })
})
