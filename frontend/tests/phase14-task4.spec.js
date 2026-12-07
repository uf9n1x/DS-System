// @vitest-environment jsdom
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { nextTick } from 'vue'
import TableView from '../src/views/TableView.vue'
import { useTableStore } from '../src/store/table'

const { getTable, getRows, toast, confirm } = vi.hoisted(() => ({
  getTable: vi.fn(),
  getRows: vi.fn(),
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
  display_name: 'E2E多字段表',
  permission: 'manage',
  fields: [
    { name: 'f_1', display_name: '姓名', field_type: 'text' },
    { name: 'f_2', display_name: '备注', field_type: 'textarea' },
    { name: 'f_3', display_name: '字段三', field_type: 'text' },
    { name: 'f_4', display_name: '字段四', field_type: 'text' },
    { name: 'f_5', display_name: '字段五', field_type: 'text' },
    { name: 'f_6', display_name: '字段六', field_type: 'text' },
  ],
}

const ROW = {
  id: 1,
  f_1: '甲',
  f_2: '第一行',
}

/**
 * 挂载资料表页，并替换掉与筛选无关的重组件。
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
        DataTable: true,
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

describe('P14-04 多字段筛选面板', () => {
  beforeEach(() => {
    getTable.mockReset()
    getRows.mockReset()
    toast.mockReset()
    confirm.mockReset()
    getTable.mockResolvedValue({ data: { table: TABLE } })
    getRows.mockResolvedValue({
      data: { rows: [ROW], total: 1, page: 1, page_size: 50 },
    })
  })

  it('筛选面板默认关闭，打开后可应用条件并生成 chips', async () => {
    const wrapper = await mountTable()

    expect(wrapper.find('[data-test="filter-panel"]').exists()).toBe(false)
    await wrapper.get('[data-test="filter-toggle"]').trigger('click')
    expect(wrapper.get('[data-test="filter-panel"]').isVisible()).toBe(true)
    expect(wrapper.findAll('[data-test="filter-panel"] input')).toHaveLength(6)

    await wrapper.get('[aria-label="筛选姓名"]').setValue('甲')
    await wrapper.get('[data-test="filter-apply"]').trigger('click')
    await flushPromises()

    expect(wrapper.find('[data-test="filter-panel"]').exists()).toBe(false)
    expect(useTableStore().filters).toEqual({ f_1: '甲' })
    expect(wrapper.get('[data-test="filter-count"]').text()).toBe('1')
    expect(wrapper.get('[data-test="active-filters"]').text()).toContain('姓名')
    expect(wrapper.get('[data-test="active-filters"]').text()).toContain('甲')

    wrapper.unmount()
  })

  it('关闭面板不会清除已生效筛选条件', async () => {
    const wrapper = await mountTable()

    await wrapper.get('[data-test="filter-toggle"]').trigger('click')
    await wrapper.get('[aria-label="筛选备注"]').setValue('第一行')
    await wrapper.get('[data-test="filter-apply"]').trigger('click')
    await flushPromises()

    await wrapper.get('[data-test="filter-toggle"]').trigger('click')
    expect(wrapper.get('[data-test="filter-panel"]').isVisible()).toBe(true)
    expect(wrapper.get('[aria-label="筛选备注"]').element.value).toBe('第一行')
    await wrapper.get('[data-test="filter-toggle"]').trigger('click')
    expect(wrapper.get('[data-test="active-filters"]').text()).toContain('第一行')

    wrapper.unmount()
  })

  it('chips 超过两行时折叠，并显示还有 N 个条件', async () => {
    const wrapper = await mountTable()
    const store = useTableStore()
    store.filters = {
      f_1: '一',
      f_2: '二',
      f_3: '三',
      f_4: '四',
      f_5: '五',
      f_6: '六',
    }
    await nextTick()

    const chips = wrapper.findAll('.filter-chip')
    expect(chips).toHaveLength(6)
    chips.forEach((chip, index) => {
      Object.defineProperty(chip.element, 'offsetTop', {
        configurable: true,
        value: index < 2 ? 0 : index < 4 ? 20 : 40,
      })
    })
    window.dispatchEvent(new Event('resize'))
    await nextTick()
    await nextTick()

    const chipsBox = wrapper.get('[data-test="active-filters"]')
    expect(chipsBox.classes()).toContain('is-clamped')
    expect(wrapper.get('.table-view__chip-toggle').text()).toBe('还有 2 个条件')

    await wrapper.get('.table-view__chip-toggle').trigger('click')
    expect(chipsBox.classes()).not.toContain('is-clamped')
    expect(wrapper.get('.table-view__chip-toggle').text()).toBe('收起条件')

    wrapper.unmount()
  })
})
