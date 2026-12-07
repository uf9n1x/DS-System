// @vitest-environment jsdom
import { beforeEach, describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import SideTree from '../src/components/SideTree.vue'
import TreeNode from '../src/components/TreeNode.vue'
import { useTreeStore } from '../src/store/tree'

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
    expect(rows[0].attributes('title')).toBe('制度库 · 分类')
    expect(rows[1].attributes('title')).toBe('人员信息表 · 资料表')
    expect(rows[1].attributes('style')).toContain('--type-tone')
    expect(rows[1].attributes('style')).not.toContain('padding-left')
  })

  it('shows the node name tooltip on hover in the rail', async () => {
    const wrapper = mount(TreeNode, {
      props: { node, collapsed: true, expandedIds: [] },
      attachTo: document.body,
    })

    await wrapper.findAll('.edge-light')[1].trigger('mouseenter')
    const tip = document.querySelector('[role="tooltip"]')
    expect(tip?.textContent.trim()).toBe('人员信息表 · 资料表')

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

  it('renders type badges and hides manage permission until hover', async () => {
    const typed = {
      id: 10,
      node_type: 'category',
      name: '制度库',
      permission: 'manage',
      children: [
        {
          id: 11,
          node_type: 'document',
          name: '制度.pdf',
          extension: 'pdf',
          permission: 'manage',
          children: [],
        },
        {
          id: 12,
          node_type: 'document',
          name: '说明.md',
          extension: 'md',
          permission: 'view',
          children: [],
        },
      ],
    }
    const wrapper = mount(TreeNode, {
      props: { node: typed, collapsed: false, expandedIds: [10] },
    })

    const rows = wrapper.findAll('.edge-light')
    expect(rows[0].text()).not.toContain('可管理')
    expect(rows[1].text()).toContain('PDF')
    expect(rows[1].text()).not.toContain('可管理')
    expect(rows[2].text()).toContain('MD')
    expect(rows[2].text()).toContain('只读')

    await rows[1].trigger('mouseenter')
    expect(rows[1].text()).toContain('可管理')
  })

  it('falls back to FILE for unknown extensions', () => {
    const wrapper = mount(TreeNode, {
      props: {
        node: {
          id: 20,
          node_type: 'document',
          name: '未知格式.xyz',
          extension: 'xyz',
          children: [],
        },
        collapsed: false,
        expandedIds: [],
      },
    })

    expect(wrapper.text()).toContain('FILE')
  })

  it('filters the tree by type badge and clears back to full tree', async () => {
    const store = useTreeStore()
    store.tree = [
      {
        id: 30,
        node_type: 'category',
        name: '制度库',
        children: [
          {
            id: 31,
            node_type: 'document',
            name: '制度.pdf',
            extension: 'pdf',
            children: [],
          },
          {
            id: 32,
            node_type: 'document',
            name: '说明.md',
            extension: 'md',
            children: [],
          },
        ],
      },
    ]
    store.expanded = [30]
    const wrapper = mount(SideTree)
    await wrapper.get('[data-test="tree-filter"]').setValue('pdf')

    expect(wrapper.text()).toContain('制度.pdf')
    expect(wrapper.text()).not.toContain('说明.md')

    await wrapper.get('[data-test="tree-filter"]').setValue('不存在')
    expect(wrapper.text()).toContain('没有匹配的内容')

    await wrapper.get('[data-test="tree-filter"]').trigger('keydown', { key: 'Escape' })
    expect(wrapper.text()).toContain('制度.pdf')
    expect(wrapper.text()).toContain('说明.md')
  })
})
