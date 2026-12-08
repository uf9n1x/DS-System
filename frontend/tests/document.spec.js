// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import DocumentReader from '../src/components/DocumentReader.vue'
import VersionTimeline from '../src/components/VersionTimeline.vue'
import { isAnyDirty } from '../src/utils/dirty'

const renderAsync = vi.fn()
const { vditorInstances } = vi.hoisted(() => ({ vditorInstances: [] }))

vi.mock('docx-preview', () => ({
  renderAsync: (...args) => renderAsync(...args),
}))

vi.mock('vditor', () => ({
  default: class FakeVditor {
    constructor(element, options) {
      this.element = element
      this.options = options
      this.value = options.value || ''
      this.destroyCalls = 0
      element.innerHTML = '<div class="vditor"><div contenteditable="true"></div></div>'
      vditorInstances.push(this)
    }

    getValue() {
      return this.value
    }

    setValue(next) {
      this.value = next
    }

    destroy() {
      this.destroyCalls += 1
    }

    insertMD(markdown) {
      this.value = `${this.value}${markdown}`
    }

    triggerAfter() {
      this.options.after()
    }
  },
}))

vi.mock('vditor/dist/index.css', () => ({}))

const versions = [
  { id: 3, version_no: 3, filename: '说明.md', size: 2048, extract_status: 'ok', created_at: '2026-12-03T10:00:00' },
  { id: 2, version_no: 2, filename: '说明.md', size: 1024, extract_status: 'ok', created_at: '2026-12-02T10:00:00' },
]

/**
 * 取最近一次创建的假 Vditor 实例。
 *
 * @returns {object} 假 Vditor 实例
 */
function latestEditor() {
  return vditorInstances.at(-1)
}

/**
 * 模拟用户在 WYSIWYG 编辑器里键入内容。
 *
 * @param {object} instance 假 Vditor 实例
 * @param {string} value 新正文
 * @returns {void}
 */
function typeInEditor(instance, value) {
  instance.value = value
  instance.options.input(value)
}

/**
 * 进入编辑态并等待按需加载的 Markdown 编辑器挂载完成。
 *
 * @param {object} wrapper DocumentReader 包装器
 * @param {object} [options] 进入选项
 * @param {boolean} [options.markdown] 是否等待 Markdown 编辑器挂载
 * @returns {Promise<void>}
 */
async function enterEdit(wrapper, { markdown = true } = {}) {
  await wrapper.get('[data-action="edit"]').trigger('click')
  if (!markdown) {
    await flushPromises()
    return
  }
  await vi.waitFor(() => {
    expect(wrapper.find('[data-test="md-editor"]').exists()).toBe(true)
  })
}

beforeEach(() => {
  renderAsync.mockReset()
  vditorInstances.length = 0
  vi.stubGlobal('fetch', vi.fn(() => Promise.resolve({
    blob: () => Promise.resolve(new Blob(['docx'])),
  })))
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('document components', () => {
  it('reader switches to edit mode and emits saved content', async () => {
    const wrapper = mount(DocumentReader, {
      props: {
        document: { can_preview: true, can_edit_text: true, title: '说明' },
        version: versions[0],
        modelValue: '第一版正文',
        previewUrl: '/preview',
        downloadUrl: '/download',
      },
    })

    expect(wrapper.text()).toContain('第一版正文')
    expect(wrapper.find('textarea').exists()).toBe(false)

    await enterEdit(wrapper)
    expect(wrapper.find('textarea').exists()).toBe(false)
    const editor = wrapper.get('[data-test="md-editor"]')
    expect(editor.exists()).toBe(true)
    const instance = latestEditor()
    expect(instance.value).toBe('第一版正文')
    instance.triggerAfter()
    typeInEditor(instance, '第二版正文')
    await wrapper.vm.$nextTick()
    await wrapper.get('[data-action="save"]').trigger('click')
    expect(wrapper.emitted('update:modelValue')[0]).toEqual(['第二版正文'])
    expect(wrapper.emitted('save')[0]).toEqual(['第二版正文'])
  })

  it('保存时优先使用编辑器 getValue 的实时内容', async () => {
    const wrapper = mount(DocumentReader, {
      props: {
        document: { can_preview: true, can_edit_text: true },
        version: { id: 3, filename: '说明.md' },
        modelValue: '旧正文',
      },
    })

    await enterEdit(wrapper)
    const instance = latestEditor()
    instance.triggerAfter()
    // 模拟输入法组合尚未结束：Vditor 内部值已更新，但 input 回调没有同步 draft
    instance.value = '编辑器实时内容'

    await wrapper.get('[data-action="save"]').trigger('click')

    expect(wrapper.emitted('update:modelValue')[0]).toEqual(['编辑器实时内容'])
    expect(wrapper.emitted('save')[0]).toEqual(['编辑器实时内容'])
  })

  it('原生 input 事件立即同步草稿，避免防抖期间漏掉脏标记', async () => {
    const wrapper = mount(DocumentReader, {
      props: {
        document: { can_preview: true, can_edit_text: true },
        version: { id: 9, filename: '说明.md' },
        modelValue: '旧正文',
      },
    })

    await enterEdit(wrapper)
    const instance = latestEditor()
    instance.triggerAfter()
    instance.value = '输入后立即离开'
    const editable = wrapper.get('[data-test="md-editor"] [contenteditable="true"]')
    editable.element.dispatchEvent(new Event('input', { bubbles: true }))
    await wrapper.vm.$nextTick()

    expect(wrapper.get('.reader__count').text()).toBe('7 字')
  })

  it('编辑器实时值为空串时保存空内容而不是回落到旧草稿', async () => {
    const wrapper = mount(DocumentReader, {
      props: {
        document: { can_preview: true, can_edit_text: true },
        version: { id: 10, filename: '空文档.md' },
        modelValue: '旧正文',
      },
    })

    await enterEdit(wrapper)
    const instance = latestEditor()
    instance.triggerAfter()
    instance.value = ''

    await wrapper.get('[data-action="save"]').trigger('click')

    expect(wrapper.emitted('save')[0]).toEqual([''])
    expect(wrapper.emitted('update:modelValue')[0]).toEqual([''])
  })

  it('修改后恢复原正文会清除脏标记', async () => {
    const wrapper = mount(DocumentReader, {
      props: {
        document: { can_preview: true, can_edit_text: true },
        version: { id: 11, filename: '恢复.md' },
        modelValue: '原始正文',
      },
    })

    await enterEdit(wrapper)
    const instance = latestEditor()
    instance.triggerAfter()
    const editable = wrapper.get('[data-test="md-editor"] [contenteditable="true"]')

    instance.value = '临时修改'
    editable.element.dispatchEvent(new Event('input', { bubbles: true }))
    await wrapper.vm.$nextTick()
    expect(isAnyDirty()).toBe(true)

    instance.value = '原始正文'
    editable.element.dispatchEvent(new Event('input', { bubbles: true }))
    await wrapper.vm.$nextTick()
    expect(isAnyDirty()).toBe(false)

    wrapper.unmount()
  })

  it('txt 编辑态仍使用 textarea 且保存回落到 draft', async () => {
    const wrapper = mount(DocumentReader, {
      props: {
        document: { can_preview: true, can_edit_text: true },
        version: { id: 4, filename: '记录.txt' },
        modelValue: '第一行',
      },
    })

    await enterEdit(wrapper, { markdown: false })
    expect(wrapper.find('[data-test="md-editor"]').exists()).toBe(false)
    const textarea = wrapper.get('textarea[aria-label="正文"]')
    await textarea.setValue('第二行')
    await wrapper.get('[data-action="save"]').trigger('click')
    expect(wrapper.emitted('save')[0]).toEqual(['第二行'])
  })

  it('只读用户不渲染编辑器，仍展示 Markdown 预览', () => {
    const wrapper = mount(DocumentReader, {
      props: {
        document: { can_preview: true, can_edit_text: false },
        version: { id: 5, filename: '只读.md' },
        modelValue: '# 只读标题',
      },
    })

    expect(wrapper.find('[data-action="edit"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="md-editor"]').exists()).toBe(false)
    expect(wrapper.find('textarea').exists()).toBe(false)
    expect(wrapper.get('.reader__markdown h1').text()).toBe('只读标题')
  })

  it('取消编辑后重新进入会重置草稿', async () => {
    const wrapper = mount(DocumentReader, {
      props: {
        document: { can_preview: true, can_edit_text: true },
        version: { id: 6, filename: '取消.md' },
        modelValue: '原始正文',
      },
    })

    await enterEdit(wrapper)
    const first = latestEditor()
    first.triggerAfter()
    typeInEditor(first, '未保存草稿')
    await wrapper.vm.$nextTick()

    await wrapper.get('[data-action="edit"]').trigger('click')
    expect(wrapper.find('[data-test="md-editor"]').exists()).toBe(false)

    await enterEdit(wrapper)
    expect(latestEditor().value).toBe('原始正文')
  })

  it('版本切换后重新进入编辑会使用新版本正文', async () => {
    const wrapper = mount(DocumentReader, {
      props: {
        document: { can_preview: true, can_edit_text: true },
        version: { id: 7, filename: '切换.md' },
        modelValue: '第一版',
      },
    })

    await enterEdit(wrapper)
    const first = latestEditor()
    first.triggerAfter()
    typeInEditor(first, '第一版草稿')
    await wrapper.vm.$nextTick()

    await wrapper.setProps({
      version: { id: 8, filename: '切换.md' },
      modelValue: '第二版',
    })
    expect(wrapper.find('[data-test="md-editor"]').exists()).toBe(false)

    await enterEdit(wrapper)
    expect(latestEditor().value).toBe('第二版')
  })

  it('reader shows download fallback for unsupported types', async () => {
    const wrapper = mount(DocumentReader, {
      props: {
        document: { can_edit_text: false },
        version: { id: 1, filename: 'archive.zip', size: 10, extract_status: 'ok' },
        modelValue: '',
        previewUrl: '/preview',
        downloadUrl: '/download',
      },
    })
    expect(wrapper.text()).toContain('不支持在线预览')
    await wrapper.get('[class="reader__download"]').trigger('click')
    expect(wrapper.emitted('download')).toHaveLength(1)
  })

  it('docx 快速切换版本时只提交最后一次渲染结果', async () => {
    let resolveFirst
    const firstGate = new Promise((resolve) => {
      resolveFirst = resolve
    })
    let firstStarted
    const firstStartedGate = new Promise((resolve) => {
      firstStarted = resolve
    })
    let secondDone
    const secondDoneGate = new Promise((resolve) => {
      secondDone = resolve
    })
    let call = 0
    renderAsync.mockImplementation(async (source, body, style) => {
      call += 1
      if (call === 1) {
        firstStarted()
        await firstGate
        body.innerHTML = '<p>第一版</p>'
        style.innerHTML = '<style>.first{color:red}</style>'
        return
      }
      body.innerHTML = '<p>第二版</p>'
      style.innerHTML = '<style>.second{color:blue}</style>'
      secondDone()
    })

    const wrapper = mount(DocumentReader, {
      props: {
        document: { can_preview: true, can_edit_text: false },
        version: { id: 1, filename: '报告.docx', size: 1024, extract_status: 'ok' },
        modelValue: '',
        previewUrl: '/preview/1',
      },
    })

    await firstStartedGate
    await wrapper.setProps({
      version: { id: 2, filename: '报告.docx', size: 2048, extract_status: 'ok' },
      previewUrl: '/preview/2',
    })
    await secondDoneGate
    await flushPromises()

    const body = wrapper.get('.reader__docx-pages').element
    const style = wrapper.get('.reader__docx-style').element
    expect(body.textContent).toContain('第二版')
    expect(body.textContent).not.toContain('第一版')
    expect(style.textContent).toContain('.second')
    expect(style.textContent).not.toContain('.first')

    resolveFirst()
    await flushPromises()

    expect(body.textContent).toContain('第二版')
    expect(body.textContent).not.toContain('第一版')
    expect(style.textContent).toContain('.second')
    expect(style.textContent).not.toContain('.first')
  })

  it('组件卸载后完成的 docx 渲染不写入当前 DOM', async () => {
    let started
    const startedGate = new Promise((resolve) => {
      started = resolve
    })
    let finish
    const finishGate = new Promise((resolve) => {
      finish = resolve
    })
    renderAsync.mockImplementation(async (source, body, style) => {
      started()
      await finishGate
      body.innerHTML = '<p>旧内容</p>'
      style.innerHTML = '<style>.old{color:red}</style>'
    })

    const wrapper = mount(DocumentReader, {
      props: {
        document: { can_preview: true, can_edit_text: false },
        version: { id: 1, filename: '报告.docx', size: 1024, extract_status: 'ok' },
        modelValue: '',
        previewUrl: '/preview/1',
      },
    })

    await startedGate
    const body = wrapper.get('.reader__docx-pages').element
    const style = wrapper.get('.reader__docx-style').element

    wrapper.unmount()
    finish()
    await flushPromises()

    expect(body.innerHTML).toBe('')
    expect(style.innerHTML).toBe('')
  })

  it('timeline highlights current version and emits rollback', async () => {
    const wrapper = mount(VersionTimeline, {
      props: {
        versions,
        currentId: 3,
        selectedId: 3,
        canManage: true,
      },
    })

    const items = wrapper.findAll('.timeline__item')
    expect(items).toHaveLength(2)
    expect(items[0].classes()).toContain('is-current')
    expect(items[0].text()).toContain('v3')
    expect(items[0].text()).toContain('2.0 KB')

    await items[1].get('[data-action="rollback"]').trigger('click')
    expect(wrapper.emitted('rollback')[0][0].id).toBe(2)
  })
})
