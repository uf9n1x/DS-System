// @vitest-environment jsdom
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { nextTick } from 'vue'
import TableView from '../src/views/TableView.vue'
import { useTableStore } from '../src/store/table'

const {
  getTable,
  getRows,
  deleteRow,
  batchDeleteRows,
  exportBlobWithMeta,
  toast,
  confirm,
  saveBlob,
} = vi.hoisted(() => ({
  getTable: vi.fn(),
  getRows: vi.fn(),
  deleteRow: vi.fn(),
  batchDeleteRows: vi.fn(),
  exportBlobWithMeta: vi.fn(),
  toast: vi.fn(),
  confirm: vi.fn(),
  saveBlob: vi.fn(),
}))

vi.mock('vue-router', () => ({
  useRouter: () => ({ push: vi.fn() }),
}))

vi.mock('../src/api/tables', () => ({
  tablesApi: {
    get: getTable,
    rows: getRows,
    deleteRow,
    batchDeleteRows,
    exportBlobWithMeta,
  },
}))

vi.mock('../src/api/client', () => ({
  errorMessage: (error, fallback = '操作失败') => error?.message || fallback,
  saveBlob,
}))

vi.mock('../src/store/ui', () => ({
  useUiStore: () => ({ toast, confirm }),
}))

const TABLE = {
  id: 7,
  display_name: '选中测试表',
  permission: 'manage',
  fields: [
    { name: 'f_1', display_name: '姓名', field_type: 'text' },
    { name: 'f_2', display_name: '材料', field_type: 'attachment' },
  ],
}

const PAGE_ONE_ROWS = [
  { id: 1, f_1: '甲' },
  { id: 2, f_1: '乙' },
]

const PAGE_TWO_ROWS = [
  { id: 3, f_1: '丙' },
]

const DataTableStub = {
  name: 'DataTable',
  props: [
    'fields',
    'rows',
    'canEdit',
    'loading',
    'error',
    'sortBy',
    'sortDir',
    'selectedIds',
  ],
  emits: [
    'edit',
    'remove',
    'sort',
    'retry',
    'attachments',
    'select-row',
    'select-page',
  ],
  template: '<div data-test="data-table-stub" />',
}

/**
 * 挂载资料表页，并用自定义桩替换 DataTable，便于直接触发选择事件。
 *
 * @returns {Promise<object>} Vue Test Utils 包装器
 */
async function mountTable() {
  const pinia = createPinia()
  setActivePinia(pinia)
  const wrapper = mount(TableView, {
    props: { tableId: '7' },
    global: {
      plugins: [pinia],
      stubs: {
        DataTable: DataTableStub,
        RowDrawer: true,
        AttachmentPanel: true,
        ConflictDialog: true,
        EmptyState: true,
      },
    },
  })
  await flushPromises()
  return wrapper
}

/**
 * 取当前渲染的 DataTable 桩组件。
 *
 * @param {object} wrapper Vue Test Utils 包装器
 * @returns {object} DataTable 桩包装器
 */
function dataTable(wrapper) {
  return wrapper.findComponent({ name: 'DataTable' })
}

describe('表格选中条', () => {
  beforeEach(() => {
    getTable.mockReset()
    getRows.mockReset()
    deleteRow.mockReset()
    batchDeleteRows.mockReset()
    exportBlobWithMeta.mockReset()
    toast.mockReset()
    confirm.mockReset()
    saveBlob.mockReset()
    getTable.mockResolvedValue({ data: { table: TABLE } })
    getRows.mockImplementation((tableId, params = {}) => Promise.resolve({
      data: {
        rows: params.page === 2 ? PAGE_TWO_ROWS : PAGE_ONE_ROWS,
        total: 60,
        page: params.page || 1,
        page_size: 50,
      },
    }))
    confirm.mockResolvedValue(true)
    deleteRow.mockResolvedValue({})
    batchDeleteRows.mockResolvedValue({
      data: { deleted_rows: 2, deleted_attachments: 3, missing: [] },
    })
    exportBlobWithMeta.mockResolvedValue({
      blob: new Blob(['xlsx']),
      headers: {},
    })
  })

  it('选中行后显示计数并传给 DataTable', async () => {
    const wrapper = await mountTable()
    expect(wrapper.find('[data-test="selection-bar"]').exists()).toBe(false)

    dataTable(wrapper).vm.$emit('select-row', 1, true)
    await nextTick()

    expect(wrapper.get('[data-test="selection-count"]').text()).toBe('已选 1 行')
    expect(dataTable(wrapper).props('selectedIds')).toEqual([1])

    wrapper.unmount()
  })

  it('翻页保留选择，全选只作用于当前页', async () => {
    const wrapper = await mountTable()

    dataTable(wrapper).vm.$emit('select-page', true)
    await nextTick()
    expect(wrapper.get('[data-test="selection-count"]').text()).toBe('已选 2 行')
    expect(dataTable(wrapper).props('selectedIds')).toEqual([1, 2])

    const next = wrapper.findAll('button').find(
      (button) => button.text() === '下一页',
    )
    await next.trigger('click')
    await flushPromises()

    expect(useTableStore().page).toBe(2)
    expect(wrapper.get('[data-test="selection-count"]').text()).toBe('已选 2 行')
    expect(dataTable(wrapper).props('selectedIds')).toEqual([1, 2])

    dataTable(wrapper).vm.$emit('select-page', true)
    await nextTick()
    expect(wrapper.get('[data-test="selection-count"]').text()).toBe('已选 3 行')

    dataTable(wrapper).vm.$emit('select-page', false)
    await nextTick()
    expect(wrapper.get('[data-test="selection-count"]').text()).toBe('已选 2 行')
    expect(dataTable(wrapper).props('selectedIds')).toEqual([1, 2])

    wrapper.unmount()
  })

  it('清空选择后归零并隐藏选中条', async () => {
    const wrapper = await mountTable()

    dataTable(wrapper).vm.$emit('select-row', 1, true)
    dataTable(wrapper).vm.$emit('select-row', 2, true)
    await nextTick()
    expect(wrapper.get('[data-test="selection-count"]').text()).toBe('已选 2 行')

    await wrapper.get('[data-test="selection-clear"]').trigger('click')
    await nextTick()

    expect(wrapper.find('[data-test="selection-bar"]').exists()).toBe(false)
    expect(dataTable(wrapper).props('selectedIds')).toEqual([])

    wrapper.unmount()
  })

  it('排序与筛选后不清空选择', async () => {
    const wrapper = await mountTable()

    dataTable(wrapper).vm.$emit('select-row', 1, true)
    await nextTick()
    expect(wrapper.get('[data-test="selection-count"]').text()).toBe('已选 1 行')

    dataTable(wrapper).vm.$emit('sort', 'f_1')
    await flushPromises()
    expect(wrapper.get('[data-test="selection-count"]').text()).toBe('已选 1 行')
    expect(dataTable(wrapper).props('selectedIds')).toEqual([1])

    await useTableStore().applyFilters('7', { f_1: '甲' })
    await flushPromises()
    expect(wrapper.get('[data-test="selection-count"]').text()).toBe('已选 1 行')
    expect(dataTable(wrapper).props('selectedIds')).toEqual([1])

    wrapper.unmount()
  })

  it('单行删除成功后从选中集合移除', async () => {
    const wrapper = await mountTable()

    dataTable(wrapper).vm.$emit('select-row', 1, true)
    dataTable(wrapper).vm.$emit('select-row', 2, true)
    await nextTick()
    expect(wrapper.get('[data-test="selection-count"]').text()).toBe('已选 2 行')

    dataTable(wrapper).vm.$emit('remove', { id: 1, f_1: '甲' })
    await flushPromises()

    expect(deleteRow).toHaveBeenCalledWith('7', 1)
    expect(wrapper.get('[data-test="selection-count"]').text()).toBe('已选 1 行')
    expect(dataTable(wrapper).props('selectedIds')).toEqual([2])

    wrapper.unmount()
  })

  it('切换表格时清空选择', async () => {
    const wrapper = await mountTable()

    dataTable(wrapper).vm.$emit('select-row', 1, true)
    await nextTick()
    expect(wrapper.find('[data-test="selection-bar"]').exists()).toBe(true)

    await wrapper.setProps({ tableId: '8' })
    await flushPromises()

    expect(wrapper.find('[data-test="selection-bar"]').exists()).toBe(false)

    wrapper.unmount()
  })

  it('批量删除当前页选中行时提示行数与附件数并在成功后汇总', async () => {
    getRows.mockResolvedValue({
      data: {
        rows: [
          {
            id: 1,
            f_1: '甲',
            _attachments: [{ id: 11 }, { id: 12 }],
            f_2: [{ id: 13 }],
          },
          {
            id: 2,
            f_1: '乙',
            _attachments: [],
            f_2: [{ id: 21 }, { id: 22 }],
          },
        ],
        total: 2,
        page: 1,
        page_size: 50,
      },
    })
    const wrapper = await mountTable()

    dataTable(wrapper).vm.$emit('select-row', 1, true)
    dataTable(wrapper).vm.$emit('select-row', 2, true)
    await nextTick()
    await wrapper.get('[data-test="selection-delete"]').trigger('click')
    await flushPromises()

    expect(confirm).toHaveBeenCalledWith({
      title: '批量删除',
      message: '删除后不可恢复，选中的 2 行共 5 个附件也会一并删除，如有需要，请先下载保存',
      confirmText: '删除',
      danger: true,
    })
    expect(batchDeleteRows).toHaveBeenCalledWith('7', [1, 2])
    expect(getRows).toHaveBeenCalledTimes(2)
    expect(wrapper.find('[data-test="selection-bar"]').exists()).toBe(false)
    expect(toast).toHaveBeenCalledWith(
      expect.stringContaining('已删除 2 行'),
      'success',
    )
    expect(toast).toHaveBeenCalledWith(
      expect.stringContaining('清理 3 个附件'),
      'success',
    )

    wrapper.unmount()
  })

  it('批量删除成功后列表刷新失败时仍提示删除成功', async () => {
    getRows.mockReset()
    getRows
      .mockResolvedValueOnce({
        data: {
          rows: [
            { id: 1, f_1: '甲' },
            { id: 2, f_1: '乙' },
          ],
          total: 2,
          page: 1,
          page_size: 50,
        },
      })
      .mockRejectedValueOnce(new Error('刷新失败'))
    const wrapper = await mountTable()

    dataTable(wrapper).vm.$emit('select-row', 1, true)
    dataTable(wrapper).vm.$emit('select-row', 2, true)
    await nextTick()
    await wrapper.get('[data-test="selection-delete"]').trigger('click')
    await flushPromises()

    expect(toast).toHaveBeenCalledWith(
      expect.stringContaining('已删除 2 行'),
      'success',
    )
    expect(toast).toHaveBeenCalledWith(
      '批量删除已完成，但列表刷新失败，请手动刷新',
      'error',
    )
    expect(toast).not.toHaveBeenCalledWith('批量删除失败', 'error')
    expect(wrapper.find('[data-test="selection-bar"]').exists()).toBe(false)

    wrapper.unmount()
  })

  it('批量删除返回 missing 时在成功提示中说明已不存在行数', async () => {
    batchDeleteRows.mockResolvedValue({
      data: { deleted_rows: 1, deleted_attachments: 0, missing: [2] },
    })
    const wrapper = await mountTable()

    dataTable(wrapper).vm.$emit('select-row', 1, true)
    dataTable(wrapper).vm.$emit('select-row', 2, true)
    await nextTick()
    await wrapper.get('[data-test="selection-delete"]').trigger('click')
    await flushPromises()

    expect(toast).toHaveBeenCalledWith(
      expect.stringContaining('1 行已不存在'),
      'success',
    )

    wrapper.unmount()
  })

  it('批量删除请求失败时保留选中并提示失败', async () => {
    batchDeleteRows.mockRejectedValue({})
    const wrapper = await mountTable()
    const loadCallsBeforeDelete = getRows.mock.calls.length

    dataTable(wrapper).vm.$emit('select-row', 1, true)
    dataTable(wrapper).vm.$emit('select-row', 2, true)
    await nextTick()
    await wrapper.get('[data-test="selection-delete"]').trigger('click')
    await flushPromises()

    expect(toast).toHaveBeenCalledWith('批量删除失败', 'error')
    expect(wrapper.find('[data-test="selection-bar"]').exists()).toBe(true)
    expect(getRows).toHaveBeenCalledTimes(loadCallsBeforeDelete)
    expect(
      wrapper.get('[data-test="selection-delete"]').attributes('disabled'),
    ).toBeUndefined()

    wrapper.unmount()
  })

  it('连续点击批量删除只发起一次请求', async () => {
    let resolveDelete
    batchDeleteRows.mockImplementation(() => new Promise((resolve) => {
      resolveDelete = resolve
    }))
    const wrapper = await mountTable()

    dataTable(wrapper).vm.$emit('select-row', 1, true)
    dataTable(wrapper).vm.$emit('select-row', 2, true)
    await nextTick()
    const deleteButton = wrapper.get('[data-test="selection-delete"]')
    await deleteButton.trigger('click')
    await deleteButton.trigger('click')
    await flushPromises()

    expect(batchDeleteRows).toHaveBeenCalledTimes(1)
    expect(deleteButton.attributes('disabled')).toBeDefined()

    resolveDelete({
      data: { deleted_rows: 2, deleted_attachments: 0, missing: [] },
    })
    await flushPromises()

    wrapper.unmount()
  })

  it('批量删除跨页选中行时提示不报具体附件数', async () => {
    confirm.mockResolvedValue(false)
    const wrapper = await mountTable()

    dataTable(wrapper).vm.$emit('select-row', 1, true)
    await nextTick()
    const next = wrapper.findAll('button').find(
      (button) => button.text() === '下一页',
    )
    await next.trigger('click')
    await flushPromises()
    dataTable(wrapper).vm.$emit('select-row', 3, true)
    await nextTick()
    await wrapper.get('[data-test="selection-delete"]').trigger('click')
    await flushPromises()

    expect(confirm).toHaveBeenCalledWith({
      title: '批量删除',
      message: '删除后不可恢复，选中的 2 行及其附件会一并删除，如有需要，请先下载保存',
      confirmText: '删除',
      danger: true,
    })
    expect(confirm.mock.calls[0][0].message).not.toContain('共')
    expect(batchDeleteRows).not.toHaveBeenCalled()

    wrapper.unmount()
  })

  it('选中导出用逗号连接 ids 且不附带筛选参数', async () => {
    const wrapper = await mountTable()

    dataTable(wrapper).vm.$emit('select-row', 1, true)
    dataTable(wrapper).vm.$emit('select-row', 3, true)
    useTableStore().filters = { f_1: 'x' }
    await nextTick()
    await wrapper.get('[data-test="selection-export"]').trigger('click')
    await flushPromises()

    expect(exportBlobWithMeta).toHaveBeenCalledTimes(1)
    const [tableId, params] = exportBlobWithMeta.mock.calls[0]
    expect(tableId).toBe('7')
    expect(params.ids).toBe('1,3')
    expect(Object.keys(params).some((key) => key.startsWith('f_'))).toBe(false)
    expect(params).toMatchObject({
      format: 'xlsx',
      sort_dir: 'asc',
    })
    expect(toast).toHaveBeenCalledWith(
      expect.stringContaining('已导出选中 2 行'),
      'success',
    )

    wrapper.unmount()
  })

  it('选中导出返回行数与选中数不一致时给出错误而不是假成功', async () => {
    const wrapper = await mountTable()

    exportBlobWithMeta.mockResolvedValue({
      blob: new Blob(['xlsx']),
      headers: { 'x-export-rows': '60' },
    })
    dataTable(wrapper).vm.$emit('select-row', 1, true)
    dataTable(wrapper).vm.$emit('select-row', 3, true)
    await nextTick()
    await wrapper.get('[data-test="selection-export"]').trigger('click')
    await flushPromises()

    expect(saveBlob).not.toHaveBeenCalled()
    expect(toast).toHaveBeenCalledWith(
      expect.stringContaining('导出结果与选中行数不一致'),
      'error',
    )
    expect(toast).not.toHaveBeenCalledWith(
      expect.stringContaining('已导出选中 2 行'),
      'success',
    )

    wrapper.unmount()
  })

  it('选中 ZIP 导出仍使用字符串 ids 并提示附件位置', async () => {
    const wrapper = await mountTable()

    dataTable(wrapper).vm.$emit('select-row', 1, true)
    dataTable(wrapper).vm.$emit('select-row', 3, true)
    useTableStore().filters = { f_1: 'x' }
    await nextTick()
    const more = wrapper.findAll('button').find(
      (button) => button.text() === '更多',
    )
    await more.trigger('click')
    const zipItem = wrapper.findAll('[role="menuitem"]').find(
      (item) => item.text() === '导出含附件（ZIP）',
    )
    await zipItem.trigger('click')
    await flushPromises()

    const [, params] = exportBlobWithMeta.mock.calls[0]
    expect(params.ids).toBe('1,3')
    expect(params.include_attachments).toBe('true')
    expect(Object.keys(params).some((key) => key.startsWith('f_'))).toBe(false)
    const message = toast.mock.calls.find(
      ([, type]) => type === 'success',
    )?.[0]
    expect(message).toContain('已导出选中 2 行')
    expect(message).toContain('ZIP 内含 Excel 与附件')

    wrapper.unmount()
  })

  it('无选中时导出仍携带当前筛选条件', async () => {
    const wrapper = await mountTable()

    useTableStore().filters = { f_1: '甲' }
    await nextTick()
    const exportButton = wrapper.findAll('button').find(
      (button) => button.text() === '导出',
    )
    await exportButton.trigger('click')
    await flushPromises()

    const [, params] = exportBlobWithMeta.mock.calls[0]
    expect(params.f_1).toBe('甲')
    expect(params.ids).toBeUndefined()

    wrapper.unmount()
  })
})
