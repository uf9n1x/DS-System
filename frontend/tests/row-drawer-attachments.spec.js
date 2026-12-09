// @vitest-environment jsdom
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import RowDrawer from '../src/components/RowDrawer.vue'

const FIELDS = [
  { name: 'f_1', display_name: '姓名', field_type: 'text' },
]

const ATTACHMENT_FIELDS = [
  { id: 7, name: 'f_2', display_name: '材料', field_type: 'attachment' },
]

const ATTACHMENTS = {
  default: [
    { id: 11, filename: '说明.txt', size: 2048, mime: 'text/plain' },
  ],
  7: [
    { id: 12, filename: '材料.pdf', size: 4096, mime: 'application/pdf' },
  ],
}

/**
 * 挂载行抽屉。
 *
 * @param {object} props 组件 props
 * @returns {object} Vue Test Utils 包装器
 */
function mountDrawer(props) {
  return mount(RowDrawer, {
    props: {
      visible: true,
      fields: FIELDS,
      ...props,
    },
    global: { stubs: { teleport: true } },
    attachTo: document.body,
  })
}

describe('RowDrawer 附件区', () => {
  it('新增行提示保存后可添加附件，且没有文件输入', () => {
    const wrapper = mountDrawer({ row: null, canEdit: true })

    expect(wrapper.text()).toContain('保存后可添加附件')
    expect(wrapper.find('input[type="file"]').exists()).toBe(false)

    wrapper.unmount()
  })

  it('编辑已保存行展示附件列表与上传入口', () => {
    const wrapper = mountDrawer({
      row: { id: 1, f_1: '张三', _attachments: ATTACHMENTS.default },
      canEdit: true,
      attachments: ATTACHMENTS,
      attachmentFields: ATTACHMENT_FIELDS,
    })

    expect(wrapper.text()).toContain('说明.txt')
    expect(wrapper.text()).toContain('材料.pdf')
    expect(wrapper.find('input[type="file"]').exists()).toBe(true)
    expect(wrapper.text()).toContain('上传附件')

    wrapper.unmount()
  })

  it('只读用户看不到上传与删除', () => {
    const wrapper = mountDrawer({
      row: { id: 1, f_1: '张三', _attachments: ATTACHMENTS.default },
      canEdit: false,
      attachments: ATTACHMENTS,
      attachmentFields: ATTACHMENT_FIELDS,
    })

    expect(wrapper.text()).toContain('说明.txt')
    expect(wrapper.find('input[type="file"]').exists()).toBe(false)
    expect(wrapper.text()).not.toContain('删除')

    wrapper.unmount()
  })

  it('新增行保存成功后展示附件区并聚焦上传入口', async () => {
    const wrapper = mountDrawer({ row: null, canEdit: true })
    expect(wrapper.text()).toContain('保存后可添加附件')

    await wrapper.setProps({
      row: { id: 2, f_1: '李四' },
      rowSaved: true,
      attachments: { default: [] },
    })

    expect(wrapper.text()).toContain('上传附件')
    expect(wrapper.find('input[type="file"]').exists()).toBe(true)

    wrapper.unmount()
  })
})
