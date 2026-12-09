import { createRouter, createWebHistory } from 'vue-router'
import LoginView from '../views/LoginView.vue'
import RegisterView from '../views/RegisterView.vue'
import ProfileView from '../views/ProfileView.vue'
import AppLayout from '../layouts/AppLayout.vue'
import CategoryView from '../views/CategoryView.vue'
import TableView from '../views/TableView.vue'
import TableDesigner from '../views/TableDesigner.vue'
import DocumentView from '../views/DocumentView.vue'
import SearchView from '../views/SearchView.vue'
import RecycleBinView from '../views/RecycleBinView.vue'
import AuditLogView from '../views/AuditLogView.vue'
import AdminUsersView from '../views/AdminUsersView.vue'
import AdminGroupsView from '../views/AdminGroupsView.vue'
import AccessRequestsView from '../views/AccessRequestsView.vue'
import MyRequestsView from '../views/MyRequestsView.vue'
import { DIRTY_MESSAGE, isAnyDirty } from '../utils/dirty'

// 路由表：登录注册独立，其余全部挂到主框架
const routes = [
  { path: '/login', name: 'login', component: LoginView },
  { path: '/register', name: 'register', component: RegisterView },
  { path: '/change-password', redirect: { name: 'profile', hash: '#password' } },
  {
    path: '/',
    component: AppLayout,
    meta: { requiresAuth: true },
    children: [
      { path: '', redirect: '/category/root' },
      { path: 'profile', name: 'profile', component: ProfileView },
      {
        path: 'category/:nodeId',
        name: 'category',
        component: CategoryView,
        props: true,
      },
      { path: 'table/:tableId', name: 'table', component: TableView, props: true },
      {
        path: 'table/:tableId/design',
        name: 'tableDesigner',
        component: TableDesigner,
        props: true,
      },
      {
        path: 'document/:documentId',
        name: 'document',
        component: DocumentView,
        props: true,
      },
      { path: 'search', name: 'search', component: SearchView },
      {
        path: 'admin/users',
        name: 'adminUsers',
        component: AdminUsersView,
        meta: { requiresAdmin: true },
      },
      {
        path: 'admin/groups',
        name: 'adminGroups',
        component: AdminGroupsView,
        meta: { requiresAdmin: true },
      },
      {
        path: 'admin/audit',
        name: 'auditLogs',
        component: AuditLogView,
        meta: { requiresAdmin: true },
      },
      {
        path: 'admin/requests',
        name: 'accessRequests',
        component: AccessRequestsView,
        meta: { requiresAdmin: true },
      },
      { path: 'my-requests', name: 'myRequests', component: MyRequestsView },
      { path: 'recycle-bin', name: 'recycleBin', component: RecycleBinView },
      {
        path: 'notifications',
        name: 'notifications',
        component: () => import('../views/NotificationsView.vue'),
      },
    ],
  },
  { path: '/:pathMatch(.*)*', redirect: '/' },
]

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes,
})

// 全局守卫：未登录跳登录，管理员页校验角色
router.beforeEach((to) => {
  const token = localStorage.getItem('token')
  if (to.meta.requiresAuth && !token) {
    return { name: 'login' }
  }
  const user = JSON.parse(localStorage.getItem('user') || 'null')
  if (token && user?.must_change_password && to.name !== 'profile') {
    return { name: 'profile', hash: '#password' }
  }
  if (to.meta.requiresAdmin) {
    if (!user || user.role !== 'admin') {
      return { name: 'category', params: { nodeId: 'root' } }
    }
  }
  // 离开有未保存内容的页面时二次确认；守卫可能早于 Pinia 安装，禁止用 store
  if (isAnyDirty() && !window.confirm(DIRTY_MESSAGE)) {
    return false
  }
  return true
})

// 关闭标签页或刷新时由浏览器做通用拦截（文案不可自定义）
window.addEventListener('beforeunload', (event) => {
  if (!isAnyDirty()) return
  event.preventDefault()
  event.returnValue = ''
})

export default router
