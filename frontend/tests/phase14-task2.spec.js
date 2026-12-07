// @vitest-environment jsdom
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import AclPanel from '../src/components/AclPanel.vue'
import { permissionLabel, permissionTone } from '../src/utils/permission'

const { aclPanel, aclPrincipals, toast } = vi.hoisted(() => ({
  aclPanel: vi.fn(),
  aclPrincipals: vi.fn(),
  toast: vi.fn(),
}))

vi.mock('../src/api/nodes', () => ({
  nodesApi: {
    aclPanel,
    aclPrincipals,
    grantAcl: vi.fn(),
    revokeAcl: vi.fn(),
  },
}))

vi.mock('../src/api/client', () => ({
  errorMessage: (error, fallback = '操作失败') => error?.message || fallback,
}))

vi.mock('../src/store/ui', () => ({
  useUiStore: () => ({ toast, confirm: vi.fn() }),
}))

const PANEL = {
  node_name: '制度库',
  permission: 'manage',
  grantable: ['view', 'edit', 'manage'],
  direct: [
    {
      id: 1,
      principal_type: 'user',
      principal_id: 9,
      principal_name: '张三',
      permission: 'view',
    },
  ],
  inherited: [
    {
      node_id: 2,
      node_name: '上级分类',
      permission: 'edit',
      entries: [
        {
          principal_type: 'user',
          principal_id: 10,
          principal_name: '李四',
          permission: 'view',
        },
      ],
    },
  ],
}

/**
 * 挂载授权面板并等待面板与可选主体加载完成。
 *
 * @returns {Promise<object>} Vue Test Utils 包装器
 */
async function mountPanel() {
  const wrapper = mount(AclPanel, { props: { nodeId: 8 } })
  await flushPromises()
  return wrapper
}

describe('权限中文映射', () => {
  it('三档权限返回中文，未知值原样返回', () => {
    expect(permissionLabel('view')).toBe('只读')
    expect(permissionLabel('edit')).toBe('可编辑')
    expect(permissionLabel('manage')).toBe('可管理')
    expect(permissionLabel('custom')).toBe('custom')
    expect(permissionLabel(null)).toBe('')
  })

  it('按权限返回徽章配色', () => {
    expect(permissionTone('view')).toContain('info')
    expect(permissionTone('edit')).toContain('warning')
    expect(permissionTone('manage')).toContain('success')
    expect(permissionTone('custom')).toContain('slate')
  })
})

describe('授权面板中文化', () => {
  beforeEach(() => {
    toast.mockReset()
    aclPanel.mockReset()
    aclPrincipals.mockReset()
    aclPanel.mockResolvedValue({ data: { panel: PANEL } })
    aclPrincipals.mockResolvedValue({
      data: {
        users: [{ id: 9, name: '张三' }],
        groups: [],
        total: 1,
      },
    })
  })

  it('当前权限、可授范围、下拉选项与继承条目均显示中文', async () => {
    const wrapper = await mountPanel()
    const text = wrapper.text()

    expect(text).toContain('当前有效权限：可管理')
    expect(text).toContain('可授范围：只读 / 可编辑 / 可管理')
    expect(text).toContain('来自「上级分类」：可编辑')
    expect(text).toContain('李四（只读）')

    const selects = wrapper.findAll('select')
    const directSelect = selects[0]
    const directOptions = directSelect.findAll('option')
    expect(directOptions.map((option) => option.text())).toEqual(['只读', '可编辑', '可管理'])
    expect(directOptions.map((option) => option.attributes('value')))
      .toEqual(['view', 'edit', 'manage'])
    expect(directSelect.element.value).toBe('view')
    expect(directOptions[directSelect.element.selectedIndex].text()).toBe('只读')

    // 新增授权下拉同样中文展示、英文枚举传值
    const draftSelect = selects[3]
    const draftOptions = draftSelect.findAll('option')
    expect(draftOptions.map((option) => option.text())).toEqual(['只读', '可编辑', '可管理'])
    expect(draftOptions.map((option) => option.attributes('value')))
      .toEqual(['view', 'edit', 'manage'])

    wrapper.unmount()
  })
})
