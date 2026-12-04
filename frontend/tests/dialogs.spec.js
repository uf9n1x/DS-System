// @vitest-environment jsdom
import { beforeEach, describe, expect, it } from 'vitest'
import { nextTick } from 'vue'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import AppToaster from '../src/components/AppToaster.vue'
import ConfirmDialog from '../src/components/ConfirmDialog.vue'
import PromptDialog from '../src/components/PromptDialog.vue'
import { useUiStore } from '../src/store/ui'

describe('feedback components', () => {
  beforeEach(() => {
    document.body.innerHTML = ''
    setActivePinia(createPinia())
  })

  it('renders and closes toast', async () => {
    const ui = useUiStore()
    const wrapper = mount(AppToaster, { attachTo: document.body })
    ui.toast('已保存', 'success', 0)
    await nextTick()
    expect(document.body.textContent).toContain('已保存')

    document.querySelector('[aria-label="关闭提示"]').click()
    await nextTick()
    expect(document.body.textContent).not.toContain('已保存')
    wrapper.unmount()
  })

  it('confirm dialog resolves false on cancel and escape', async () => {
    const ui = useUiStore()
    const wrapper = mount(ConfirmDialog, { attachTo: document.body })

    const byCancel = ui.confirm({ message: '确定？' })
    await nextTick()
    const cancelButton = Array.from(document.querySelectorAll('button'))
      .find((button) => button.textContent.includes('取消'))
    cancelButton.click()
    await expect(byCancel).resolves.toBe(false)

    const byEscape = ui.confirm({ message: '确定？' })
    await nextTick()
    for (let index = 0; index < 4; index += 1) await nextTick()
    const escapeTarget = document.querySelector('[role="dialog"] button')
    escapeTarget.dispatchEvent(
      new KeyboardEvent('keydown', { key: 'Escape', bubbles: true })
    )
    await expect(byEscape).resolves.toBe(false)
    wrapper.unmount()
  })

  it('prompt dialog returns input value', async () => {
    const ui = useUiStore()
    const wrapper = mount(PromptDialog, { attachTo: document.body })
    const pending = ui.prompt({ label: '名称', defaultValue: '旧名称' })
    await nextTick()

    const input = document.querySelector('[role="dialog"] input')
    expect(input.value).toBe('旧名称')
    input.value = '新名称'
    input.dispatchEvent(new Event('input'))
    document.querySelector('[role="dialog"]').dispatchEvent(
      new Event('submit', { bubbles: true, cancelable: true })
    )
    await expect(pending).resolves.toBe('新名称')
    wrapper.unmount()
  })
})
