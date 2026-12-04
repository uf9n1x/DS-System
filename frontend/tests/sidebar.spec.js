// @vitest-environment jsdom
import { beforeEach, describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import SideTree from '../src/components/SideTree.vue'
import TreeNode from '../src/components/TreeNode.vue'

const node = {
  id: 1,
  node_type: 'category',
  name: '制度库',
  children: [
    {
      id: 2,
      node_type: 'table',
      name: '人员信息表',
      children: [],
    },
  ],
}

describe('sidebar tree', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('flattens descendants into the icon rail when collapsed', () => {
    const wrapper = mount(TreeNode, {
      props: { node, collapsed: true, expandedIds: [] },
    })

    const rows = wrapper.findAll('.edge-light')
    expect(rows).toHaveLength(2)
    expect(rows[0].attributes('title')).toBe('制度库')
    expect(rows[1].attributes('title')).toBe('人员信息表')
    expect(rows[1].attributes('style')).toBeUndefined()
  })

  it('shows the node name tooltip on hover in the rail', async () => {
    const wrapper = mount(TreeNode, {
      props: { node, collapsed: true, expandedIds: [] },
      attachTo: document.body,
    })

    await wrapper.findAll('.edge-light')[1].trigger('mouseenter')
    const tip = document.querySelector('[role="tooltip"]')
    expect(tip?.textContent.trim()).toBe('人员信息表')

    await wrapper.findAll('.edge-light')[1].trigger('mouseleave')
    expect(document.querySelector('[role="tooltip"]')).toBeNull()
  })

  it('keeps descendants hidden until expanded when the rail is open', () => {
    const wrapper = mount(TreeNode, {
      props: { node, collapsed: false, expandedIds: [] },
    })

    expect(wrapper.findAll('.edge-light')).toHaveLength(1)
  })

  it('centers the rail toggle and narrows the panel', async () => {
    const wrapper = mount(SideTree, { attachTo: document.body })
    await wrapper.get('button[aria-label="收起侧栏"]').trigger('click')

    expect(wrapper.get('aside').attributes('style')).toContain('72px')
    expect(wrapper.get('[data-test="rail-header"]').classes()).toContain('justify-center')
    expect(wrapper.find('button[aria-label="展开侧栏"]').exists()).toBe(true)
  })
})
