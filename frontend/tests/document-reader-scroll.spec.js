// @vitest-environment jsdom
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import DocumentReader from '../src/components/DocumentReader.vue'

/**
 * 构造一个外层滚动容器，模拟 AppLayout 的 overflow-y-auto。
 *
 * @returns {{scroll: HTMLElement, host: HTMLElement}} 滚动容器与挂载点
 */
function mountWithScroller() {
  const scroll = document.createElement('div')
  const host = document.createElement('div')
  scroll.appendChild(host)
  document.body.appendChild(scroll)
  // jsdom 不解析 Tailwind 类，用内联样式表达"这是滚动容器"
  scroll.style.overflowY = 'auto'
  Object.defineProperty(scroll, 'scrollTop', {
    configurable: true,
    writable: true,
    value: 900,
  })
  return { scroll, host }
}

describe('DocumentReader 预览滚动位置', () => {
  it('切换文档时把外层滚动容器复位到顶部', async () => {
    const { scroll, host } = mountWithScroller()
    const wrapper = mount(DocumentReader, {
      props: {
        document: { id: 50, can_preview: true },
        version: { id: 1, filename: '说明.txt' },
        modelValue: '正文',
      },
      attachTo: host,
    })
    await wrapper.vm.$nextTick()
    // 初次挂载即应从头展示
    expect(scroll.scrollTop).toBe(0)

    scroll.scrollTop = 900
    await wrapper.setProps({
      document: { id: 51, can_preview: true },
      version: { id: 2, filename: '另一份.txt' },
      modelValue: '另一份正文',
    })
    await wrapper.vm.$nextTick()
    // 换文档后不能沿用上一篇的滚动位置
    expect(scroll.scrollTop).toBe(0)

    wrapper.unmount()
    scroll.remove()
  })

  it('同一文档重新打开时也复位到顶部', async () => {
    const { scroll, host } = mountWithScroller()
    const wrapper = mount(DocumentReader, {
      props: {
        document: { id: 50, can_preview: true },
        version: { id: 1, filename: '报告.pdf' },
        modelValue: '',
      },
      attachTo: host,
    })
    await wrapper.vm.$nextTick()

    scroll.scrollTop = 1200
    // 同一个文档/版本再渲染一次（侧栏重复点击同一节点）
    await wrapper.setProps({
      document: { id: 50, can_preview: true },
      version: { id: 1, filename: '报告.pdf' },
    })
    await wrapper.vm.$nextTick()
    await wrapper.vm.$nextTick()
    expect(scroll.scrollTop).toBe(0)

    wrapper.unmount()
    scroll.remove()
  })
})
