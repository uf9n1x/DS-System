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
})
