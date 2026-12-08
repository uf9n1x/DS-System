// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import DocumentReader from '../src/components/DocumentReader.vue'
import VersionTimeline from '../src/components/VersionTimeline.vue'

const renderAsync = vi.fn()

vi.mock('docx-preview', () => ({
  renderAsync: (...args) => renderAsync(...args),
}))

const versions = [
  { id: 3, version_no: 3, filename: '说明.md', size: 2048, extract_status: 'ok', created_at: '2026-12-03T10:00:00' },
  { id: 2, version_no: 2, filename: '说明.md', size: 1024, extract_status: 'ok', created_at: '2026-12-02T10:00:00' },
]

beforeEach(() => {
  renderAsync.mockReset()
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

    await wrapper.get('[data-action="edit"]').trigger('click')
    const textarea = wrapper.get('textarea')
    expect(textarea.element.value).toBe('第一版正文')
    await textarea.setValue('第二版正文')
    await wrapper.get('[data-action="save"]').trigger('click')
    expect(wrapper.emitted('update:modelValue')[0]).toEqual(['第二版正文'])
    expect(wrapper.emitted('save')[0]).toEqual(['第二版正文'])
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
