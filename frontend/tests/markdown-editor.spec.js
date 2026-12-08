// @vitest-environment jsdom
import { describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'

const instances = []
const { uploadImage, resignImages } = vi.hoisted(() => ({
  uploadImage: vi.fn(),
  resignImages: vi.fn(),
}))

vi.mock('../src/api/documents', () => ({
  documentsApi: {
    uploadImage,
    resignImages,
  },
}))

vi.mock('vditor', () => ({
  default: class FakeVditor {
    constructor(element, options) {
      this.element = element
      this.options = options
      this.value = options.value || ''
      this.getValueCalls = 0
      this.setValueCalls = []
      this.destroyCalls = 0
      instances.push(this)
    }

    getValue() {
      this.getValueCalls += 1
      return this.value
    }

    setValue(next) {
      this.setValueCalls.push(next)
      this.value = next
    }

    destroy() {
      this.destroyCalls += 1
    }

    triggerAfter() {
      this.options.after()
    }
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
    instance.triggerAfter()
    await wrapper.setProps({ modelValue: 'B' })
    expect(instance.value).toBe('B')
  })

  it('暴露 getValue 供保存时取最新内容', () => {
    const wrapper = mount(MarkdownEditor, { props: { modelValue: '正文' } })
    instances.at(-1).triggerAfter()
    expect(wrapper.vm.getValue()).toBe('正文')
  })

  it('ready 前 getValue 返回 prop，不访问未就绪实例', () => {
    const wrapper = mount(MarkdownEditor, { props: { modelValue: '正文\n' } })
    const instance = instances.at(-1)
    expect(wrapper.vm.getValue()).toBe('正文')
    expect(instance.getValueCalls).toBe(0)
  })

  it('ready 前外部变化只记最新值，ready 后同步一次', async () => {
    const wrapper = mount(MarkdownEditor, { props: { modelValue: 'A' } })
    const instance = instances.at(-1)
    await wrapper.setProps({ modelValue: 'B' })
    await wrapper.setProps({ modelValue: 'C' })
    expect(instance.setValueCalls).toEqual([])
    instance.triggerAfter()
    expect(instance.setValueCalls).toEqual(['C'])
  })

  it('ready 前卸载不销毁，ready 后销毁一次且不再同步', () => {
    const wrapper = mount(MarkdownEditor, { props: { modelValue: 'A' } })
    const instance = instances.at(-1)
    wrapper.unmount()
    expect(instance.destroyCalls).toBe(0)
    instance.triggerAfter()
    expect(instance.destroyCalls).toBe(1)
    expect(instance.setValueCalls).toEqual([])
  })

  it('保留行末两个空格，避免破坏 Markdown 硬换行', async () => {
    const wrapper = mount(MarkdownEditor, { props: { modelValue: '正文' } })
    const options = instances.at(-1).options
    options.input('正文  \n')
    await wrapper.vm.$nextTick()
    expect(wrapper.emitted('update:modelValue').at(-1)).toEqual(['正文  '])
  })

  it('只去掉末尾自动换行，保留代码块内部空行', async () => {
    const wrapper = mount(MarkdownEditor, { props: { modelValue: '' } })
    const options = instances.at(-1).options
    options.input('```\ncode\n\n```\n')
    await wrapper.vm.$nextTick()
    expect(wrapper.emitted('update:modelValue').at(-1)).toEqual([
      '```\ncode\n\n```',
    ])
  })

  it('图片上传成功后返回可直接插入的 URL', async () => {
    uploadImage.mockResolvedValue({
      data: { image: { url: '/api/documents/1/images/a.png?exp=1&sig=x' } },
    })
    mount(MarkdownEditor, { props: { modelValue: '', documentId: '1' } })
    const handler = instances.at(-1).options.upload.handler

    const result = await handler([new File(['x'], 'a.png', { type: 'image/png' })])

    expect(uploadImage).toHaveBeenCalledWith('1', expect.any(File))
    expect(result).toContain('/api/documents/1/images/a.png')
  })

  it('图片上传失败时返回错误文案而不是抛出', async () => {
    uploadImage.mockRejectedValue({
      response: { data: { error: '单张图片不能超过 5MB' } },
    })
    mount(MarkdownEditor, { props: { modelValue: '', documentId: '1' } })
    const handler = instances.at(-1).options.upload.handler

    const result = await handler([new File(['x'], 'big.png', { type: 'image/png' })])

    expect(result).toBe('单张图片不能超过 5MB')
  })
})
