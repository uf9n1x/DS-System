// @vitest-environment jsdom
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import ContentCard from '../src/components/ContentCard.vue'
import EmptyState from '../src/components/EmptyState.vue'
import SegmentedControl from '../src/components/SegmentedControl.vue'

describe('content components', () => {
  it('segmented control emits the selected value', async () => {
    const wrapper = mount(SegmentedControl, {
      props: {
        modelValue: 'all',
        label: '内容筛选',
        options: [
          { value: 'all', label: '全部', count: 3 },
          { value: 'table', label: '表', count: 1 },
          { value: 'document', label: '文档' },
        ],
      },
    })

    const buttons = wrapper.findAll('button')
    expect(buttons).toHaveLength(3)
    expect(buttons[0].attributes('aria-pressed')).toBe('true')
    expect(buttons[0].text()).toContain('3')

    await buttons[1].trigger('click')
    expect(wrapper.emitted('update:modelValue')[0]).toEqual(['table'])
  })

  it('content card exposes metadata and emits open and remove', async () => {
    const item = {
      id: 7,
      node_type: 'table',
      name: '制度清单',
      permission: 'manage',
      updated_at: '2026-12-01T10:00:00',
    }
    const wrapper = mount(ContentCard, {
      props: { item, canManage: true },
    })

    expect(wrapper.text()).toContain('制度清单')
    expect(wrapper.text()).toContain('资料表')
    expect(wrapper.text()).toContain('2026-12-01')
    expect(wrapper.text()).toContain('可管理')

    await wrapper.get('[data-test="card-main"]').trigger('click')
    expect(wrapper.emitted('open')[0]).toEqual([item])

    await wrapper.get('[data-test="card-remove"]').trigger('click')
    expect(wrapper.emitted('remove')[0]).toEqual([item])
  })

  it('empty state only renders an action when provided', async () => {
    const plain = mount(EmptyState, { props: { text: '暂无内容' } })
    expect(plain.find('button').exists()).toBe(false)

    const actionable = mount(EmptyState, {
      props: { text: '暂无内容', actionLabel: '新建' },
    })
    await actionable.get('button').trigger('click')
    expect(actionable.emitted('action')).toHaveLength(1)
  })
})
