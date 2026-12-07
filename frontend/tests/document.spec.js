// @vitest-environment jsdom
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import DocumentReader from '../src/components/DocumentReader.vue'
import VersionTimeline from '../src/components/VersionTimeline.vue'

const versions = [
  { id: 3, version_no: 3, filename: '说明.md', size: 2048, extract_status: 'ok', created_at: '2026-12-03T10:00:00' },
  { id: 2, version_no: 2, filename: '说明.md', size: 1024, extract_status: 'ok', created_at: '2026-12-02T10:00:00' },
]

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
