// @vitest-environment jsdom
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import PageHeader from '../src/components/PageHeader.vue'
import StatusPill from '../src/components/StatusPill.vue'
import MemberTransfer from '../src/components/MemberTransfer.vue'

describe('admin components', () => {
  it('page header renders title, meta and actions slot', () => {
    const wrapper = mount(PageHeader, {
      props: { title: '用户管理', meta: '12 人' },
      slots: { actions: '<button>新建</button>' },
    })
    expect(wrapper.get('h1').text()).toBe('用户管理')
    expect(wrapper.text()).toContain('12 人')
    expect(wrapper.get('button').text()).toBe('新建')
  })

  it('status pill maps known states', () => {
    const pending = mount(StatusPill, { props: { status: 'pending' } })
    expect(pending.text()).toBe('待审核')
    expect(pending.classes()).toContain('is-pending')

    const active = mount(StatusPill, { props: { status: 'active' } })
    expect(active.text()).toBe('正常')
  })

  it('member transfer moves users between columns and emits ids', async () => {
    const wrapper = mount(MemberTransfer, {
      props: {
        visible: true,
        users: [
          { id: 1, username: 'zhangsan' },
          { id: 2, username: 'lisi' },
        ],
        modelValue: [1],
      },
      global: { stubs: { teleport: true } },
    })

    const left = wrapper.get('[data-list="available"]')
    expect(left.text()).not.toContain('zhangsan')
    expect(left.text()).toContain('lisi')

    await left.get('[data-user="2"]').trigger('click')
    expect(wrapper.emitted('update:modelValue')[0]).toEqual([[1, 2]])

    const right = wrapper.get('[data-list="selected"]')
    await right.get('[data-user="1"]').trigger('click')
    expect(wrapper.emitted('update:modelValue')[1]).toEqual([[2]])
  })
})
