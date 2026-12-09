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
  toast,
  confirm,
} = vi.hoisted(() => ({
  getTable: vi.fn(),
  getRows: vi.fn(),
  deleteRow: vi.fn(),
  toast: vi.fn(),
  confirm: vi.fn(),
}))

vi.mock('vue-router', () => ({
  useRouter: () => ({ push: vi.fn() }),
}))

vi.mock('../src/api/tables', () => ({
  tablesApi: {
    get: getTable,
    rows: getRows,
    deleteRow,
  },
}))

vi.mock('../src/api/client', () => ({
  errorMessage: (error, fallback = '操作失败') => error?.message || fallback,
  saveBlob: vi.fn(),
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
    toast.mockReset()
    confirm.mockReset()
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
})
