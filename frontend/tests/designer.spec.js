// @vitest-environment jsdom
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import TableDesigner from '../src/views/TableDesigner.vue'

const replace = vi.fn()
const toast = vi.fn()
const loadMeta = vi.fn()

vi.mock('vue-router', () => ({
  useRouter: () => ({ replace, push: vi.fn() }),
}))

vi.mock('../src/store/table', () => ({
  useTableStore: () => ({
    meta: { permission: 'view', fields: [] },
    loadMeta,
  }),
}))

vi.mock('../src/store/ui', () => ({
  useUiStore: () => ({ toast }),
}))

describe('table designer guard', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    replace.mockReset()
    toast.mockReset()
    loadMeta.mockReset()
    loadMeta.mockResolvedValue(undefined)
  })

  it('redirects non-manage user away from designer', async () => {
    mount(TableDesigner, {
      props: { tableId: '7' },
      global: { stubs: { RouterLink: true } },
    })
    await flushPromises()

    expect(loadMeta).toHaveBeenCalledWith('7')
    expect(toast).toHaveBeenCalledWith(
      '只有可管理用户才能修改字段设计',
      'error',
    )
    expect(replace).toHaveBeenCalledWith({
      name: 'table',
      params: { tableId: '7' },
    })
  })
})
