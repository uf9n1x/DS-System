// @vitest-environment jsdom
import { beforeEach, describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import AttachmentPanel from '../src/components/AttachmentPanel.vue'

const items = [
  { id: 1, filename: '说明.txt', size: 2048 },
]

describe('attachment panel', () => {
  beforeEach(() => {
    document.body.innerHTML = ''
  })

  it('readonly panel only keeps download', async () => {
    const wrapper = mount(AttachmentPanel, {
      props: { visible: true, items, canEdit: false },
      attachTo: document.body,
    })

    expect(wrapper.text()).toContain('说明.txt')
    expect(wrapper.find('.attachment-panel__download').exists()).toBe(true)
    expect(wrapper.find('.attachment-panel__remove').exists()).toBe(false)
    expect(wrapper.find('.attachment-panel__upload').exists()).toBe(false)

    await wrapper.get('.attachment-panel__download').trigger('click')
    expect(wrapper.emitted('download')[0][0].id).toBe(1)
  })

  it('editable panel exposes upload and delete', async () => {
    const wrapper = mount(AttachmentPanel, {
      props: { visible: true, items, canEdit: true },
      attachTo: document.body,
    })

    expect(wrapper.find('.attachment-panel__remove').exists()).toBe(true)
    expect(wrapper.find('.attachment-panel__upload').exists()).toBe(true)
  })

  it('shows total count and size', () => {
    const wrapper = mount(AttachmentPanel, {
      props: {
        visible: true,
        items: [
          { id: 1, filename: 'a.txt', size: 1024 },
          { id: 2, filename: 'b.txt', size: 3072 },
        ],
        canEdit: false,
      },
      attachTo: document.body,
    })

    expect(wrapper.text()).toContain('共 2 个')
    expect(wrapper.text()).toContain('4.0 KB')
  })

  it('renders thumbnail for image attachments', () => {
    const wrapper = mount(AttachmentPanel, {
      props: {
        visible: true,
        items: [{ id: 3, filename: '图.png', size: 100, mime: 'image/png' }],
        canEdit: false,
        thumbnails: { 3: 'blob:preview-3' },
      },
      attachTo: document.body,
    })

    const image = wrapper.find('.attachment-panel__thumb')
    expect(image.exists()).toBe(true)
    expect(image.attributes('src')).toBe('blob:preview-3')
  })

  it('upload entry exposes a file input for editable users', () => {
    const wrapper = mount(AttachmentPanel, {
      props: { visible: true, items: [], canEdit: true },
      attachTo: document.body,
    })

    const upload = wrapper.get('.attachment-panel__upload')
    expect(upload.text()).toContain('上传附件')
    expect(upload.find('input[type="file"]').exists()).toBe(true)
  })
})
