// @vitest-environment jsdom
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { nextTick } from 'vue'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import DocumentReader from '../src/components/DocumentReader.vue'
import RowDrawer from '../src/components/RowDrawer.vue'
import { DIRTY_MESSAGE, isAnyDirty, useDirtyGuard } from '../src/utils/dirty'

const { vditorInstances } = vi.hoisted(() => ({ vditorInstances: [] }))

vi.mock('vditor', () => ({
  default: class FakeVditor {
    constructor(element, options) {
      this.element = element
      this.options = options
      this.value = options.value || ''
      element.innerHTML = '<div class="vditor"><div contenteditable="true"></div></div>'
      vditorInstances.push(this)
    }

    getValue() {
      return this.value
    }

    setValue(next) {
      this.value = next
    }

    destroy() {}

    triggerAfter() {
      this.options.after()
    }
  },
}))

vi.mock('vditor/dist/index.css', () => ({}))

describe('dirty guard', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vditorInstances.length = 0
  })

  it('registers, marks dirty and unregisters without Pinia', () => {
    const guard = useDirtyGuard('unit-a')
    expect(isAnyDirty()).toBe(false)
    guard.register()
    expect(isAnyDirty()).toBe(false)
    guard.markDirty()
    expect(guard.isDirty()).toBe(true)
    expect(isAnyDirty()).toBe(true)
    guard.markClean()
    expect(isAnyDirty()).toBe(false)
    guard.markDirty()
    guard.unregister()
    expect(isAnyDirty()).toBe(false)
  })

  it('supports multiple dirty keys at the same time', () => {
    const first = useDirtyGuard('unit-b')
    const second = useDirtyGuard('unit-c')
    first.register()
    second.register()
    first.markDirty()
    second.markDirty()
    first.unregister()
    expect(isAnyDirty()).toBe(true)
    second.unregister()
    expect(isAnyDirty()).toBe(false)
  })

  it('reader keeps draft when version change is rejected', async () => {
    const confirm = vi.fn().mockResolvedValue(false)
    const wrapper = mount(DocumentReader, {
      props: {
        document: { can_preview: true, can_edit_text: true },
        version: { id: 2, filename: 'note.md' },
        modelValue: '第二版正文',
      },
    })
    const { useUiStore } = await import('../src/store/ui')
    useUiStore().confirm = confirm

    await wrapper.get('[data-action="edit"]').trigger('click')
    await vi.waitFor(() => {
      expect(wrapper.find('[data-test="md-editor"]').exists()).toBe(true)
    })
    const instance = vditorInstances.at(-1)
    instance.triggerAfter()
    instance.value = '未保存草稿'
    instance.options.input('未保存草稿')
    await wrapper.vm.$nextTick()
    const allowed = await wrapper.vm.requestVersionChange(1)
    expect(allowed).toBe(false)
    expect(confirm).toHaveBeenCalledWith(expect.objectContaining({
      message: DIRTY_MESSAGE,
      cancelText: '留在本页',
      confirmText: '放弃修改离开',
    }))
    expect(wrapper.get('[data-test="md-editor"]').exists()).toBe(true)
    expect(wrapper.get('.reader__count').text()).toBe('5 字')
    expect(isAnyDirty()).toBe(true)
    wrapper.unmount()
    expect(isAnyDirty()).toBe(false)
  })

  it('reader allows version change without confirm when not editing', async () => {
    const confirm = vi.fn()
    const { useUiStore } = await import('../src/store/ui')
    useUiStore().confirm = confirm
    const wrapper = mount(DocumentReader, {
      props: {
        document: { can_preview: true, can_edit_text: true },
        version: { id: 2, filename: 'note.md' },
        modelValue: '第二版正文',
      },
    })

    await expect(wrapper.vm.requestVersionChange(1)).resolves.toBe(true)
    expect(confirm).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('row drawer asks before closing a changed row', async () => {
    const confirm = vi.fn().mockResolvedValueOnce(false).mockResolvedValueOnce(true)
    const { useUiStore } = await import('../src/store/ui')
    useUiStore().confirm = confirm
    const wrapper = mount(RowDrawer, {
      props: {
        visible: true,
        fields: [{ name: 'f_1', display_name: '名称', field_type: 'text' }],
        row: { f_1: '旧值' },
      },
      attachTo: document.body,
      global: { stubs: { teleport: true } },
    })

    await wrapper.get('[data-field="f_1"]').setValue('新值')
    await wrapper.get('.row-drawer__close').trigger('click')
    await nextTick()
    expect(wrapper.emitted('close')).toBeUndefined()

    await wrapper.get('.row-drawer__close').trigger('click')
    await nextTick()
    expect(confirm).toHaveBeenCalledTimes(2)
    expect(wrapper.emitted('close')).toHaveLength(1)
    wrapper.unmount()
  })

  it('row drawer keeps dirty after failed save and asks before close', async () => {
    // 第一次关闭取消，第二次关闭确认放弃
    const confirm = vi.fn().mockResolvedValueOnce(false).mockResolvedValueOnce(true)
    const { useUiStore } = await import('../src/store/ui')
    useUiStore().confirm = confirm
    const wrapper = mount(RowDrawer, {
      props: {
        visible: true,
        fields: [{ name: 'f_1', display_name: '名称', field_type: 'text' }],
        row: { f_1: '旧值' },
      },
      attachTo: document.body,
      global: { stubs: { teleport: true } },
    })

    await wrapper.get('[data-field="f_1"]').setValue('新值')
    expect(isAnyDirty()).toBe(true)
    await wrapper.get('[data-action="submit"]').trigger('click')
    expect(wrapper.emitted('submit')[0][0]).toEqual({ f_1: '新值' })
    expect(confirm).not.toHaveBeenCalled()
    // 保存失败：saving true→false，visible 仍为 true，脏标记必须保留
    await wrapper.setProps({ saving: true })
    expect(isAnyDirty()).toBe(true)
    await wrapper.get('.row-drawer__close').trigger('click')
    await nextTick()
    expect(confirm).not.toHaveBeenCalled()
    expect(wrapper.emitted('close')).toBeUndefined()

    await wrapper.setProps({ saving: false })
    expect(isAnyDirty()).toBe(true)
    await wrapper.get('.row-drawer__close').trigger('click')
    await flushPromises()
    expect(confirm).toHaveBeenCalledTimes(1)
    expect(wrapper.emitted('close')).toBeUndefined()

    await wrapper.get('.row-drawer__close').trigger('click')
    await flushPromises()
    expect(confirm).toHaveBeenCalledTimes(2)
    expect(wrapper.emitted('close')).toHaveLength(1)
    expect(isAnyDirty()).toBe(false)
    wrapper.unmount()
  })

  it('row drawer clears dirty when parent closes after successful save', async () => {
    const confirm = vi.fn()
    const { useUiStore } = await import('../src/store/ui')
    useUiStore().confirm = confirm
    const wrapper = mount(RowDrawer, {
      props: {
        visible: true,
        fields: [{ name: 'f_1', display_name: '名称', field_type: 'text' }],
        row: { f_1: '旧值' },
      },
      attachTo: document.body,
      global: { stubs: { teleport: true } },
    })

    await wrapper.get('[data-field="f_1"]').setValue('新值')
    await wrapper.get('[data-action="submit"]').trigger('click')
    expect(isAnyDirty()).toBe(true)

    // 父组件保存成功：saving 结束且 visible=false，不应再询问
    await wrapper.setProps({ saving: true })
    await wrapper.setProps({ visible: false, saving: false })
    await nextTick()
    expect(isAnyDirty()).toBe(false)
    expect(confirm).not.toHaveBeenCalled()
    wrapper.unmount()
  })
})
