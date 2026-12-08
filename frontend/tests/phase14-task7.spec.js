// @vitest-environment jsdom
import { describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import DocumentReader from '../src/components/DocumentReader.vue'
import {
  isRenderableImageSource,
  renderMarkdown,
} from '../src/utils/markdown'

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

const DATA_IMAGE = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+ip1sAAAAASUVORK5CYII='
const VALID_SIG = 'a'.repeat(64)
const SIGNED_IMAGE = `/api/documents/1/images/abc12345.png?exp=1&sig=${VALID_SIG}`

/**
 * 把渲染结果解析为 DOM 容器，便于断言标签与属性。
 *
 * @param {string} html 渲染后的 HTML
 * @returns {HTMLElement} 临时容器
 */
function parse(html) {
  const container = document.createElement('div')
  container.innerHTML = html
  return container
}

describe('P14-07 Markdown 渲染', () => {
  it('渲染标题、列表与 fenced code', () => {
    const root = parse(renderMarkdown([
      '# 一级标题',
      '',
      '- 甲',
      '- 乙',
      '',
      '```js',
      'const answer = 42',
      '```',
    ].join('\n')))

    expect(root.querySelector('h1')?.textContent).toBe('一级标题')
    expect([...root.querySelectorAll('li')].map((item) => item.textContent))
      .toEqual(['甲', '乙'])
    expect(root.querySelector('pre code')?.textContent).toContain('const answer = 42')
  })

  it('清除 script、iframe、onerror 与 javascript: 链接', () => {
    const root = parse(renderMarkdown([
      '# 安全',
      '',
      '<script>window.__pwned = true</script>',
      '',
      '<img src="x" onerror="window.__pwned = true">',
      '',
      '<iframe src="https://evil.example"></iframe>',
      '',
      '[点我](javascript:alert(1))',
    ].join('\n')))

    expect(root.querySelector('script')).toBeNull()
    expect(root.querySelector('iframe')).toBeNull()
    expect(root.querySelector('[onerror]')).toBeNull()
    expect(root.querySelector('a[href^="javascript:"]')).toBeNull()
    // 任何元素都不得残留事件属性
    const eventAttributes = [...root.querySelectorAll('*')].flatMap((element) => (
      [...element.attributes]
        .map((attribute) => attribute.name)
        .filter((name) => name.toLowerCase().startsWith('on'))
    ))
    expect(eventAttributes).toEqual([])
  })

  it('相对路径图片替换为文本占位，不输出 img', () => {
    const root = parse(renderMarkdown('![相对](images/a.png)'))

    expect(root.querySelector('img')).toBeNull()
    expect(root.textContent).toContain('（图片：相对 — 相对路径图片需改为可访问链接）')

    const withoutAlt = parse(renderMarkdown('![](images/b.png)'))
    expect(withoutAlt.querySelector('img')).toBeNull()
    expect(withoutAlt.textContent).toContain('（图片：images/b.png')
  })

  it('签名图片 URL 正常渲染为 img', () => {
    const root = parse(renderMarkdown(
      `![图](${SIGNED_IMAGE})`,
    ))

    expect(root.querySelector('img')).not.toBeNull()
    expect(root.querySelector('img').getAttribute('src'))
      .toBe(SIGNED_IMAGE)
    expect(root.textContent).not.toContain('相对路径图片')
  })

  it('协议相对地址、路径穿越与 javascript: 图片仍被拦截', () => {
    const root = parse(renderMarkdown([
      '![协议相对](//evil.example/a.png)',
      '',
      `![穿越](/api/documents/1/images/../secret.png?exp=1&sig=${VALID_SIG})`,
      '',
      '![脚本](javascript:alert(1))',
    ].join('\n')))

    expect(root.querySelector('img')).toBeNull()
  })

  it('签名图片 URL 严格校验查询参数与路径边界', () => {
    expect(isRenderableImageSource(SIGNED_IMAGE)).toBe(true)
    expect(isRenderableImageSource(
      `/api/documents/1/images/abc12345.png?sig=${VALID_SIG}&exp=1`
    )).toBe(true)

    const invalid = [
      `/api/documents/1/images/abc12345.png?exp=1&sig=x`,
      `/api/documents/1/images/abc12345.png?exp=abc&sig=${VALID_SIG}`,
      `/api/documents/1/images/abc12345.png?exp=1&sig=${VALID_SIG}&x=1`,
      `/api/documents/1/images/abc12345.PNG?exp=1&sig=${VALID_SIG}`,
      `/api/documents/1/images/%2e%2e/abc12345.png?exp=1&sig=${VALID_SIG}`,
      `/api/documents/1/images/../abc12345.png?exp=1&sig=${VALID_SIG}`,
      `/api/documents/1/images/a\\b.png?exp=1&sig=${VALID_SIG}`,
      `/api/documents/1/images/a@b.png?exp=1&sig=${VALID_SIG}`,
      `/api/documents/1/images/a#b.png?exp=1&sig=${VALID_SIG}`,
      '//evil.example/a.png',
      'javascript:alert(1)',
    ]
    invalid.forEach((src) => {
      expect(isRenderableImageSource(src)).toBe(false)
    })
  })

  it('data URI 图片保留并带 lazy/no-referrer', () => {
    const root = parse(renderMarkdown(`![图](${DATA_IMAGE})`))
    const image = root.querySelector('img')

    expect(image).not.toBeNull()
    expect(image.getAttribute('src')).toBe(DATA_IMAGE)
    expect(image.getAttribute('alt')).toBe('图')
    expect(image.getAttribute('loading')).toBe('lazy')
    expect(image.getAttribute('referrerpolicy')).toBe('no-referrer')
  })

  it('http(s) 图片保留并带 lazy/no-referrer，链接新窗口打开', () => {
    const root = parse(renderMarkdown(
      '![远程](https://example.com/a.png)\n\n[外链](https://example.com)'
    ))
    const image = root.querySelector('img')
    const link = root.querySelector('a')

    expect(image.getAttribute('loading')).toBe('lazy')
    expect(image.getAttribute('referrerpolicy')).toBe('no-referrer')
    expect(link.getAttribute('target')).toBe('_blank')
    expect(link.getAttribute('rel')).toBe('noopener noreferrer')
  })
})

describe('P14-07 DocumentReader 只读预览', () => {
  it('view 权限用户看到渲染后的 Markdown，且没有编辑按钮', () => {
    const wrapper = mount(DocumentReader, {
      props: {
        document: { can_preview: true, can_edit_text: false, title: '说明' },
        version: { id: 1, filename: '只读说明.md' },
        modelValue: '# 只读标题\n\n正文内容',
      },
    })

    expect(wrapper.find('[data-action="edit"]').exists()).toBe(false)
    expect(wrapper.find('textarea').exists()).toBe(false)
    expect(wrapper.get('.reader__markdown h1').text()).toBe('只读标题')
    expect(wrapper.get('.reader__markdown').text()).toContain('正文内容')

    wrapper.unmount()
  })

  it('txt 只读用户仍使用 pre 展示原文', () => {
    const wrapper = mount(DocumentReader, {
      props: {
        document: { can_preview: true, can_edit_text: false },
        version: { id: 2, filename: '记录.txt' },
        modelValue: '第一行\n第二行',
      },
    })

    expect(wrapper.find('[data-action="edit"]').exists()).toBe(false)
    expect(wrapper.get('pre.reader__prose').text()).toContain('第一行')
    expect(wrapper.find('.reader__markdown').exists()).toBe(false)

    wrapper.unmount()
  })

  it('admin 有编辑权限时仍可进入编辑并保存', async () => {
    const wrapper = mount(DocumentReader, {
      props: {
        document: { can_preview: true, can_edit_text: true, title: '说明' },
        version: { id: 3, filename: '可编辑.md' },
        modelValue: '# 标题\n\n旧正文',
      },
    })

    await wrapper.get('[data-action="edit"]').trigger('click')
    await vi.waitFor(() => {
      expect(wrapper.find('[data-test="md-editor"]').exists()).toBe(true)
    })
    expect(wrapper.find('textarea').exists()).toBe(false)
    const instance = vditorInstances.at(-1)
    expect(instance.value).toBe('# 标题\n\n旧正文')
    instance.triggerAfter()
    instance.value = '# 标题\n\n新正文'
    instance.options.input('# 标题\n\n新正文')
    await wrapper.vm.$nextTick()
    await wrapper.get('[data-action="save"]').trigger('click')
    expect(wrapper.emitted('update:modelValue')[0]).toEqual(['# 标题\n\n新正文'])
    expect(wrapper.emitted('save')[0]).toEqual(['# 标题\n\n新正文'])

    wrapper.unmount()
  })

  it('暴露 isEditing 反映正文编辑态', async () => {
    const wrapper = mount(DocumentReader, {
      props: {
        document: { can_preview: true, can_edit_text: true },
        version: { id: 4, filename: '可编辑.md' },
        modelValue: '# 标题',
      },
    })

    expect(wrapper.vm.isEditing()).toBe(false)
    await wrapper.get('[data-action="edit"]').trigger('click')
    expect(wrapper.vm.isEditing()).toBe(true)
    wrapper.unmount()
  })
})
