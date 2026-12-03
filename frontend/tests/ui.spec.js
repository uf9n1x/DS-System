// @vitest-environment jsdom
import { beforeEach, describe, expect, it } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { useUiStore } from '../src/store/ui'

describe('ui store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('adds and dismisses toast', () => {
    const ui = useUiStore()
    const id = ui.toast('保存成功', 'success', 0)
    expect(ui.toasts).toHaveLength(1)
    expect(ui.toasts[0]).toMatchObject({ id, message: '保存成功', type: 'success' })
    ui.dismissToast(id)
    expect(ui.toasts).toHaveLength(0)
  })

  it('confirm resolves true or false', async () => {
    const ui = useUiStore()
    const accepted = ui.confirm({ message: '继续？' })
    ui.resolveConfirm(true)
    await expect(accepted).resolves.toBe(true)

    const rejected = ui.confirm({ message: '继续？' })
    ui.resolveConfirm(false)
    await expect(rejected).resolves.toBe(false)
  })

  it('prompt resolves value or null', async () => {
    const ui = useUiStore()
    const value = ui.prompt({ defaultValue: 'abc' })
    ui.resolvePrompt('abc')
    await expect(value).resolves.toBe('abc')

    const cancelled = ui.prompt({ defaultValue: 'abc' })
    ui.resolvePrompt(null)
    await expect(cancelled).resolves.toBeNull()
  })
})
