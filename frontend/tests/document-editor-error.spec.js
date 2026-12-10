// @vitest-environment jsdom
import { describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'

// 模拟 MarkdownEditor chunk 加载失败：DocumentReader 应展示可见错误并禁用保存
vi.mock('../src/components/MarkdownEditor.vue', () => {
  throw new Error('chunk load failed')
})

const DocumentReader = (await import('../src/components/DocumentReader.vue')).default

describe('DocumentReader 编辑器加载失败', () => {
  it('显示可见错误提示并禁用保存', async () => {
    const wrapper = mount(DocumentReader, {
      props: {
        document: { can_preview: true, can_edit_text: true },
        version: { id: 3, filename: '说明.md' },
        modelValue: '旧正文',
      },
    })

    await wrapper.get('[data-action="edit"]').trigger('click')

    await vi.waitFor(() => {
      expect(wrapper.text()).toContain('编辑器加载失败，请刷新页面后重试')
    })
    // chunk 404 后旧标签页必须能一键刷新恢复，而不是卡在错误占位
    expect(wrapper.get('.reader__editor-reload').text()).toBe('刷新页面')

    const save = wrapper.get('[data-action="save"]')
    expect(save.attributes('disabled')).toBeDefined()
    await save.trigger('click')
    expect(wrapper.emitted('save')).toBeUndefined()
  })
})
