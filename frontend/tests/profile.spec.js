// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import { nextTick } from 'vue'
import ProfileView from '../src/views/ProfileView.vue'
import PasswordForm from '../src/components/PasswordForm.vue'
import AppLayout from '../src/layouts/AppLayout.vue'
import { useAuthStore } from '../src/store/auth'
import { useUiStore } from '../src/store/ui'
import { useTreeStore } from '../src/store/tree'
import appRouter from '../src/router/index.js'

const { get, patch, post, toast } = vi.hoisted(() => ({
  get: vi.fn(),
  patch: vi.fn(),
  post: vi.fn(),
  toast: vi.fn(),
}))

vi.mock('../src/api/client', () => ({
  default: { get, patch, post },
  errorMessage: (error, fallback = '操作失败') => (
    error?.response?.data?.error || fallback
  ),
}))

const PROFILE = {
  id: 7,
  username: 'alice',
  email: 'alice@example.com',
  role: 'admin',
  status: 'active',
  must_change_password: false,
  created_at: '2026-12-09T10:30:00',
}

/**
 * 创建一个只包含个人页与登录页的内存路由。
 *
 * @returns {object} Vue Router 实例
 */
function buildRouter() {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/profile', name: 'profile', component: ProfileView },
      { path: '/login', name: 'login', component: { template: '<div>登录</div>' } },
    ],
  })
}

/**
 * 挂载个人页，注入 Pinia 与内存路由。
 *
 * @param {string} [hash] 初始 hash
 * @returns {Promise<{wrapper: object, router: object, auth: object}>} 挂载结果
 */
async function mountProfile(hash = '') {
  const pinia = createPinia()
  setActivePinia(pinia)
  const router = buildRouter()
  await router.push(`/profile${hash}`)
  await router.isReady()
  const wrapper = mount(ProfileView, {
    attachTo: document.body,
    global: { plugins: [pinia, router] },
  })
  await flushPromises()
  return { wrapper, router, auth: useAuthStore() }
}

describe('个人页', () => {
  beforeEach(() => {
    localStorage.clear()
    get.mockReset()
    patch.mockReset()
    post.mockReset()
    toast.mockReset()
    get.mockResolvedValue({ data: { user: PROFILE } })
    patch.mockResolvedValue({
      data: { user: { ...PROFILE, email: 'new@example.com' } },
    })
  })

  afterEach(() => {
    document.body.innerHTML = ''
    vi.restoreAllMocks()
  })

  it('展示用户名、角色、状态与注册时间', async () => {
    const { wrapper } = await mountProfile()

    expect(wrapper.get('h1').text()).toBe('个人设置')
    expect(wrapper.text()).toContain('alice')
    expect(wrapper.text()).toContain('管理员')
    expect(wrapper.text()).toContain('正常')
    expect(wrapper.text()).toContain('2026-12-09')
    wrapper.unmount()
  })

  it('保存邮箱调用接口并更新 store', async () => {
    const { wrapper, auth } = await mountProfile()
    const ui = useUiStore()
    const toastSpy = vi.spyOn(ui, 'toast')

    await wrapper.get('#profile-email').setValue('new@example.com')
    await wrapper.get('[data-test="save-email"]').trigger('click')
    await flushPromises()

    expect(patch).toHaveBeenCalledWith('/auth/me', { email: 'new@example.com' })
    expect(auth.user.email).toBe('new@example.com')
    expect(JSON.parse(localStorage.getItem('user')).email).toBe('new@example.com')
    expect(toastSpy).toHaveBeenCalledWith('邮箱已保存', 'success')
    wrapper.unmount()
  })

  it('密码卡包含保存与取消，取消清空输入且不跳转', async () => {
    const { wrapper, router } = await mountProfile()

    expect(wrapper.find('#password').exists()).toBe(true)
    const buttons = wrapper.findAll('#password button')
    expect(buttons.map((button) => button.text())).toEqual(['保存', '取消'])

    await wrapper.get('#old-password').setValue('TestPass123')
    await wrapper.get('#new-password').setValue('Changed2026x')
    await wrapper.get('#confirm-password').setValue('Changed2026x')
    await wrapper.findAll('#password button')[1].trigger('click')
    await nextTick()

    expect(wrapper.get('#old-password').element.value).toBe('')
    expect(wrapper.get('#new-password').element.value).toBe('')
    expect(wrapper.get('#confirm-password').element.value).toBe('')
    expect(router.currentRoute.value.name).toBe('profile')
    expect(post).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('改密成功清空登录态并跳登录页', async () => {
    localStorage.setItem('token', 'token')
    const { wrapper, router, auth } = await mountProfile()
    const ui = useUiStore()
    const toastSpy = vi.spyOn(ui, 'toast')
    post.mockResolvedValue({ data: { message: '密码修改成功' } })

    await wrapper.get('#old-password').setValue('TestPass123')
    await wrapper.get('#new-password').setValue('Changed2026x')
    await wrapper.get('#confirm-password').setValue('Changed2026x')
    await wrapper.findAll('#password button')[0].trigger('click')
    await flushPromises()

    expect(post).toHaveBeenCalledWith('/auth/change-password', {
      old_password: 'TestPass123',
      new_password: 'Changed2026x',
    })
    expect(localStorage.getItem('token')).toBeNull()
    expect(auth.user).toBeNull()
    expect(router.currentRoute.value.name).toBe('login')
    expect(toastSpy).toHaveBeenCalledWith('密码已修改，请重新登录', 'success')
    wrapper.unmount()
  })

  it('带 #password 挂载时聚焦原密码输入框', async () => {
    const originalScroll = Element.prototype.scrollIntoView
    const scrollSpy = vi.fn()
    Element.prototype.scrollIntoView = scrollSpy
    try {
      const { wrapper } = await mountProfile('#password')
      await nextTick()

      expect(scrollSpy).toHaveBeenCalledTimes(1)
      expect(document.activeElement?.id).toBe('old-password')
      wrapper.unmount()
    } finally {
      Element.prototype.scrollIntoView = originalScroll
    }
  })
})

describe('主框架强制改密', () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  /**
   * 挂载 AppLayout 并返回树加载与 toast 的监视器。
   *
   * @param {boolean} mustChange 是否处于强制改密状态
   * @returns {Promise<{wrapper: object, loadSpy: Function, toastSpy: Function}>} 挂载结果
   */
  async function mountLayout(mustChange) {
    const pinia = createPinia()
    setActivePinia(pinia)
    const auth = useAuthStore()
    auth.token = 'token'
    auth.user = {
      id: 1,
      username: 'alice',
      role: 'user',
      status: 'active',
      must_change_password: mustChange,
    }
    const tree = useTreeStore()
    const loadSpy = vi.spyOn(tree, 'load').mockResolvedValue()
    const toastSpy = vi.spyOn(useUiStore(), 'toast')
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        {
          path: '/profile',
          name: 'profile',
          component: { template: '<div />' },
        },
      ],
    })
    await router.push('/profile')
    await router.isReady()
    const wrapper = mount(AppLayout, {
      shallow: true,
      global: { plugins: [pinia, router] },
    })
    await flushPromises()
    return { wrapper, loadSpy, toastSpy }
  }

  it('强制改密用户不加载树且不弹 403 错误', async () => {
    const { wrapper, loadSpy, toastSpy } = await mountLayout(true)

    expect(loadSpy).not.toHaveBeenCalled()
    expect(toastSpy).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('正常用户仍加载一次树', async () => {
    const { wrapper, loadSpy, toastSpy } = await mountLayout(false)

    expect(loadSpy).toHaveBeenCalledTimes(1)
    expect(toastSpy).not.toHaveBeenCalled()
    wrapper.unmount()
  })
})

describe('密码表单', () => {
  beforeEach(() => {
    localStorage.clear()
    post.mockReset()
  })

  it('取消只清空并 emit cancel，不跳转', async () => {
    const router = buildRouter()
    await router.push('/profile')
    await router.isReady()
    const wrapper = mount(PasswordForm, {
      global: {
        plugins: [createPinia(), router],
      },
    })

    await wrapper.get('#old-password').setValue('old-pass1')
    await wrapper.get('#new-password').setValue('new-pass1')
    await wrapper.get('#confirm-password').setValue('new-pass1')
    await wrapper.findAll('button')[1].trigger('click')

    expect(wrapper.emitted('cancel')).toHaveLength(1)
    expect(wrapper.get('#old-password').element.value).toBe('')
    expect(post).not.toHaveBeenCalled()
    expect(router.currentRoute.value.name).toBe('profile')
    wrapper.unmount()
  })
})

describe('个人页路由', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  it('/change-password 重定向到 profile 且带 #password', async () => {
    localStorage.setItem('token', 'token')
    localStorage.setItem('user', JSON.stringify(PROFILE))

    await appRouter.push('/change-password')
    await appRouter.isReady()

    expect(appRouter.currentRoute.value.name).toBe('profile')
    expect(appRouter.currentRoute.value.hash).toBe('#password')
  })

  it('must_change_password 用户访问 /table/1 被导向 profile', async () => {
    localStorage.setItem('token', 'token')
    localStorage.setItem('user', JSON.stringify({
      ...PROFILE,
      must_change_password: true,
    }))

    await appRouter.push('/table/1')
    await appRouter.isReady()

    expect(appRouter.currentRoute.value.name).toBe('profile')
    expect(appRouter.currentRoute.value.hash).toBe('#password')
  })
})
