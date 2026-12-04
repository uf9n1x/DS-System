// @vitest-environment jsdom
import { beforeEach, describe, expect, it } from 'vitest'
import { nextTick } from 'vue'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ConfirmDialog from '../src/components/ConfirmDialog.vue'
import PromptDialog from '../src/components/PromptDialog.vue'
import { useUiStore } from '../src/store/ui'

describe('dialog accessibility', () => {
  beforeEach(() => {
    document.body.innerHTML = ''
    setActivePinia(createPinia())
  })

  it('traps focus inside confirm dialog and restores trigger', async () => {
    const trigger = document.createElement('button')
    trigger.textContent = '打开'
    document.body.appendChild(trigger)
    trigger.focus()

    const ui = useUiStore()
    const wrapper = mount(ConfirmDialog, { attachTo: document.body })
    const pending = ui.confirm({ title: '确认', message: '继续？' })
    for (let index = 0; index < 4; index += 1) await nextTick()

    const dialog = document.querySelector('[role="dialog"]')
    const buttons = dialog.querySelectorAll('button')
    buttons[buttons.length - 1].focus()
    dialog.dispatchEvent(
      new KeyboardEvent('keydown', { key: 'Tab', bubbles: true, cancelable: true })
    )
    expect(document.activeElement).toBe(buttons[0])

    dialog.dispatchEvent(
      new KeyboardEvent('keydown', { key: 'Escape', bubbles: true })
    )
    await expect(pending).resolves.toBe(false)
    await nextTick()
    expect(document.activeElement).toBe(trigger)
    wrapper.unmount()
  })

  it('restores focus after prompt closes', async () => {
    const trigger = document.createElement('button')
    trigger.textContent = '重命名'
    document.body.appendChild(trigger)
    trigger.focus()

    const ui = useUiStore()
    const wrapper = mount(PromptDialog, { attachTo: document.body })
    const pending = ui.prompt({ title: '重命名', label: '名称' })
    for (let index = 0; index < 4; index += 1) await nextTick()
    expect(document.activeElement.tagName).toBe('INPUT')

    document.querySelector('[role="dialog"]').dispatchEvent(
      new KeyboardEvent('keydown', { key: 'Escape', bubbles: true })
    )
    await expect(pending).resolves.toBeNull()
    await nextTick()
    expect(document.activeElement).toBe(trigger)
    wrapper.unmount()
  })
})
