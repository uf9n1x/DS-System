// @vitest-environment jsdom
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import TableView from '../src/views/TableView.vue'

const { toast, confirm, importRows, saveBlob } = vi.hoisted(() => ({
  toast: vi.fn(),
  confirm: vi.fn(),
  importRows: vi.fn(),
  saveBlob: vi.fn(),
}))

vi.mock('vue-router', () => ({
  useRouter: () => ({ push: vi.fn() }),
}))

vi.mock('../src/api/tables', () => ({
  tablesApi: { importRows },
}))

vi.mock('../src/api/client', () => ({
  // 保持与真实实现一致的错误摘要提取逻辑
  errorMessage: (error, fallback = '操作失败') => (
    error?.response?.data?.error || fallback
  ),
  saveBlob,
}))

vi.mock('../src/store/table', () => ({
  useTableStore: () => ({
    meta: {
      permission: 'manage',
      display_name: 'E2E/报告:表',
      fields: [
        { name: 'f_1', display_name: '姓名', field_type: 'text' },
        { name: 'f_2', display_name: '数量', field_type: 'int' },
      ],
    },
    rows: [],
    total: 0,
    page: 1,
    pageSize: 50,
    filters: {},
    sortBy: null,
    sortDir: 'asc',
    loading: false,
    loadMeta: vi.fn().mockResolvedValue(undefined),
    loadRows: vi.fn().mockResolvedValue(undefined),
    goPage: vi.fn(),
    applyFilters: vi.fn(),
  }),
}))

vi.mock('../src/store/ui', () => ({
  useUiStore: () => ({ toast, confirm }),
}))

const ERROR_MESSAGE = '导入校验失败，整批未写入：第 2 行「数量」必须是整数'
const REPORT = Buffer.from('PK\x03\x04report', 'binary').toString('base64')

/**
 * 挂载资料表页，并把与导入无关的重组件替换为桩，避免测试负担。
 *
 * @returns {object} Vue Test Utils 包装器
 */
function mountTable() {
  return mount(TableView, {
    props: { tableId: '7' },
    global: {
      stubs: {
        DataTable: true,
        RowDrawer: true,
        AttachmentPanel: true,
        ConflictDialog: true,
        EmptyState: true,
      },
    },
  })
}

/**
 * 打开「更多」菜单并通过模板内文件输入触发导入。
 *
 * @param {object} wrapper Vue Test Utils 包装器
 * @param {File} file 待导入文件
 * @returns {Promise<void>}
 */
async function importFile(wrapper, file) {
  const moreButton = wrapper.findAll('button').find(
    (button) => button.text().includes('更多'),
  )
  expect(moreButton).toBeTruthy()
  await moreButton.trigger('click')

  const input = wrapper.get('.table-view__menu-upload input[type="file"]')
  Object.defineProperty(input.element, 'files', {
    configurable: true,
    value: [file],
  })
  await input.trigger('change')
  await flushPromises()
}

describe('导入错误报告', () => {
  beforeEach(() => {
    toast.mockReset()
    confirm.mockReset()
    importRows.mockReset()
    saveBlob.mockReset()
  })

  it('detail.report 存在时渲染常驻错误条和下载入口', async () => {
    importRows.mockRejectedValueOnce({
      response: {
        status: 400,
        data: {
          error: ERROR_MESSAGE,
          detail: { errors: [{ row: 2, column: '数量' }], report: REPORT },
        },
      },
    })
    const wrapper = mountTable()
    await flushPromises()

    await importFile(wrapper, new File(['bad'], '错误示例.xlsx'))

    const errorBar = wrapper.get('[data-test="import-error"]')
    expect(errorBar.text()).toContain(ERROR_MESSAGE)
    expect(errorBar.get('[data-test="import-error-download"]').text())
      .toBe('下载错误报告')
    // 原 toast 仍保留，报告入口只是补充
    expect(toast).toHaveBeenCalledWith(
      `${ERROR_MESSAGE}（可先点「下载导入模板」按表头填写）`,
      'error',
    )
    wrapper.unmount()
  })

  it('detail.report 不存在时不渲染错误条', async () => {
    importRows.mockRejectedValueOnce({
      response: {
        status: 400,
        data: {
          error: ERROR_MESSAGE,
          detail: { errors: [{ row: 2, column: '数量' }] },
        },
      },
    })
    const wrapper = mountTable()
    await flushPromises()

    await importFile(wrapper, new File(['bad'], '错误示例.xlsx'))

    expect(wrapper.find('[data-test="import-error"]').exists()).toBe(false)
    expect(toast).toHaveBeenCalled()
    wrapper.unmount()
  })

  it('下载报告时用表名与时间戳生成安全 xlsx 文件名', async () => {
    importRows.mockRejectedValueOnce({
      response: {
        status: 400,
        data: {
          error: ERROR_MESSAGE,
          detail: { errors: [], report: REPORT },
        },
      },
    })
    const wrapper = mountTable()
    await flushPromises()
    await importFile(wrapper, new File(['bad'], '错误示例.xlsx'))

    await wrapper.get('[data-test="import-error-download"]').trigger('click')

    expect(saveBlob).toHaveBeenCalledTimes(1)
    const [blob, filename] = saveBlob.mock.calls[0]
    expect(blob.type).toBe(
      'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    expect(filename).toMatch(/^导入错误_E2E_报告_表_\d{8}-\d{6}\.xlsx$/)
    wrapper.unmount()
  })
})
