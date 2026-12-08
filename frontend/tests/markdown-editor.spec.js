// @vitest-environment jsdom
import { describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'

const instances = []

vi.mock('vditor', () => ({
  default: class FakeVditor {
    constructor(element, options) {
      this.element = element
      this.options = options
      this.value = options.value || ''
      instances.push(this)
    }

    getValue() {
      return this.value
    }

    setValue(next) {
      this.value = next
    }

    destroy() {}
  },
}))

vi.mock('vditor/dist/index.css', () => ({}))

const MarkdownEditor = (await import('../src/components/MarkdownEditor.vue')).default

describe('MarkdownEditor', () => {
  it('用本地 cdn 初始化，避免断网白屏', () => {
    mount(MarkdownEditor, { props: { modelValue: '# 标题' } })
    expect(instances.at(-1).options.cdn).toBe('/assets/vditor')
  })

  it('使用 wysiwyg 模式并关闭本地缓存', () => {
    mount(MarkdownEditor, { props: { modelValue: '' } })
    const options = instances.at(-1).options
    expect(options.mode).toBe('wysiwyg')
    expect(options.cache.enable).toBe(false)
  })

  it('输入回调把内容同步给父组件', async () => {
    const wrapper = mount(MarkdownEditor, { props: { modelValue: '' } })
    const options = instances.at(-1).options
    options.input('# 新标题')
    await wrapper.vm.$nextTick()
    expect(wrapper.emitted('update:modelValue').at(-1)).toEqual(['# 新标题'])
  })

  it('去掉 Vditor 自动补的末尾换行，避免误判为脏', async () => {
    const wrapper = mount(MarkdownEditor, { props: { modelValue: '正文' } })
    const options = instances.at(-1).options
    options.input('正文\n')
    await wrapper.vm.$nextTick()
    expect(wrapper.emitted('update:modelValue')).toBeUndefined()
  })

  it('外部内容变化时调用 setValue 同步', async () => {
    const wrapper = mount(MarkdownEditor, { props: { modelValue: 'A' } })
    const instance = instances.at(-1)
    await wrapper.setProps({ modelValue: 'B' })
    expect(instance.value).toBe('B')
  })

  it('暴露 getValue 供保存时取最新内容', () => {
    const wrapper = mount(MarkdownEditor, { props: { modelValue: '正文' } })
    expect(wrapper.vm.getValue()).toBe('正文')
  })
})
