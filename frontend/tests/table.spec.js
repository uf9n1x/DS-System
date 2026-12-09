// @vitest-environment jsdom
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import DataTable from '../src/components/DataTable.vue'
import RowDrawer from '../src/components/RowDrawer.vue'

const fields = [
  { name: 'f_1', display_name: '名称', field_type: 'text' },
  { name: 'f_2', display_name: '数量', field_type: 'int' },
  { name: 'f_3', display_name: '启用', field_type: 'bool' },
]

const rows = [
  { id: 1, f_1: '甲', f_2: 12, f_3: true },
  { id: 2, f_1: null, f_2: null, f_3: false },
]

describe('table components', () => {
  it('renders empty values, numeric alignment and row actions', async () => {
    const wrapper = mount(DataTable, {
      props: { fields, rows, canEdit: true, loading: false, selectedIds: [1] },
    })

    expect(wrapper.text()).toContain('甲')
    expect(wrapper.text()).toContain('12')
    expect(wrapper.text()).toContain('是')
    expect(wrapper.text()).toContain('否')
    expect(wrapper.findAll('[data-empty="true"]').length).toBeGreaterThan(0)
    expect(wrapper.get('[data-field="f_2"]').classes()).toContain('is-number')
    expect(wrapper.get('[data-action="edit"]').isVisible()).toBe(true)
    expect(wrapper.get('[data-field="f_1"]').classes())
      .not.toContain('data-table__sticky-left')
    expect(wrapper.get('th.data-table__select-col').classes())
      .toContain('data-table__sticky-left')
    expect(wrapper.get('input[aria-label="全选本页"]').exists()).toBe(true)
    expect(wrapper.findAll('tbody input[type="checkbox"]')).toHaveLength(2)
    expect(wrapper.get('tbody input[aria-label="选择第 1 行"]').exists()).toBe(true)
    expect(wrapper.get('tbody input[aria-label="选择第 2 行"]').exists()).toBe(true)
    expect(wrapper.get('.data-table__sticky-right').classes())
      .toContain('data-table__sticky-right')
    expect(wrapper.get('[data-field="f_1"] .data-table__cell-text').attributes('title'))
      .toBe('甲')

    const selectedRow = wrapper.findAll('tbody tr')[0]
    expect(selectedRow.classes()).toContain('is-selected')
    expect(selectedRow.attributes('aria-selected')).toBe('true')
    expect(wrapper.findAll('tbody tr')[1].attributes('aria-selected')).toBe('false')

    await wrapper.get('[data-action="edit"]').trigger('click')
    expect(wrapper.emitted('edit')[0][0].id).toBe(1)

    await wrapper.get('[data-action="remove"]').trigger('click')
    expect(wrapper.emitted('remove')[0][0].id).toBe(1)
  })

  it('emits page and row selection with page-local checkbox state', async () => {
    const wrapper = mount(DataTable, {
      props: { fields, rows, canEdit: false, loading: false, selectedIds: [1] },
    })

    const header = wrapper.get('input[aria-label="全选本页"]')
    expect(header.element.checked).toBe(false)
    expect(header.element.indeterminate).toBe(true)

    await header.setValue(true)
    expect(wrapper.emitted('select-page')).toEqual([[true]])

    const rowBoxes = wrapper.findAll('tbody input[type="checkbox"]')
    expect(rowBoxes[0].element.checked).toBe(true)
    expect(rowBoxes[1].element.checked).toBe(false)
    await rowBoxes[1].setValue(true)
    expect(wrapper.emitted('select-row')[0]).toEqual([2, true])

    const all = mount(DataTable, {
      props: { fields, rows, canEdit: false, loading: false, selectedIds: [1, 2] },
    })
    const allHeader = all.get('input[aria-label="全选本页"]')
    expect(allHeader.element.checked).toBe(true)
    expect(allHeader.element.indeterminate).toBe(false)
  })

  it('keeps header unchecked when there are no page rows or only off-page selections', () => {
    const empty = mount(DataTable, {
      props: { fields, rows: [], canEdit: false, loading: false, selectedIds: [] },
    })
    const emptyHeader = empty.get('input[aria-label="全选本页"]')
    expect(emptyHeader.element.checked).toBe(false)
    expect(emptyHeader.element.indeterminate).toBe(false)

    const offPage = mount(DataTable, {
      props: { fields, rows, canEdit: false, loading: false, selectedIds: [99] },
    })
    const offPageHeader = offPage.get('input[aria-label="全选本页"]')
    expect(offPageHeader.element.checked).toBe(false)
    expect(offPageHeader.element.indeterminate).toBe(false)
  })

  it('shows skeleton while loading and retry on error', async () => {
    const loading = mount(DataTable, {
      props: { fields, rows: [], canEdit: false, loading: true },
    })
    expect(loading.findAll('.data-table__skeleton').length).toBeGreaterThan(0)

    const failed = mount(DataTable, {
      props: { fields, rows: [], canEdit: false, loading: false, error: '加载失败' },
    })
    await failed.get('[data-action="retry"]').trigger('click')
    expect(failed.emitted('retry')).toHaveLength(1)
  })

  it('row drawer validates required fields and emits typed values', async () => {
    const drawerFields = [
      { name: 'f_1', display_name: '名称', field_type: 'text', is_required: true },
      { name: 'f_2', display_name: '数量', field_type: 'int' },
    ]
    const wrapper = mount(RowDrawer, {
      props: { visible: true, fields: drawerFields, row: null },
      attachTo: document.body,
      global: { stubs: { teleport: true } },
    })

    await wrapper.get('[data-action="submit"]').trigger('click')
    expect(wrapper.text()).toContain('必填')
    expect(wrapper.emitted('submit')).toBeUndefined()

    await wrapper.get('[data-field="f_1"]').setValue('合同 A')
    await wrapper.get('[data-field="f_2"]').setValue('3')
    await wrapper.get('[data-action="submit"]').trigger('click')
    expect(wrapper.emitted('submit')[0][0]).toEqual({ f_1: '合同 A', f_2: 3 })
  })
})
