# DS-System 知识库 第五阶段实施计划：前端主框架与页面

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把现有三平级页面改造成“左侧分类树 + 右侧内容区”的资料库主框架，落地分类页、表数据页、表设计页、文档页、授权面板、用户管理、审计、回收站与全局搜索。

**Architecture:** 单页应用内用 `AppLayout` 承载固定侧树与顶栏，`ContentPane` 按路由切换。状态用 Pinia 分域（auth/tree/table/document/notification），API 调用集中在 `src/api/`，组件只负责展示与交互。

**Tech Stack:** Vue 3.5、Vue Router 4.6、Pinia 3.0、Tailwind CSS 3.4、Vite 7.2、axios 1.13、pdfjs-dist、mammoth。

**Spec:** `docs/superpowers/specs/2026-12-02-ds-system-knowledge-base-design.md`

**前置计划:** 第一至第四阶段计划（后端接口全部可用）

## Global Constraints

- 命令在 `D:\Mytools\Code_editor\All_code_project\other\DS-System\frontend` 执行；安装依赖用 `npm install`。
- 全部文案中文；错误提示直接展示后端 `error` 字段。
- 权限驱动的按钮显隐：`view` 可看，`edit` 可增改行/传版本，`manage` 可建/删/移动/授权。
- 树节点 `restricted=true` 时只显示名称与“申请访问”按钮，不展开子节点。
- 保密节点不会出现在树与搜索结果中，前端不做额外过滤。
- 表数据页不自动保存；离开有未保存修改时必须提示。
- 409 冲突弹窗提供「覆盖」与「重新加载」两个动作。
- 所有新增 Vue 组件使用 `<script setup>`；函数写中文注释。
- 不引入 E2E 框架；关键交互用人工验收清单覆盖。
- 每个任务结束运行 `npm run build` 确认可编译；通过后**必须立即 `git commit`**（格式见仓库根 `AGENTS.md`），并回写本计划复选框。

---

## 文件结构（第五阶段）

```text
frontend/src/
├── api/
│   ├── client.js            # axios 实例与拦截器
│   ├── nodes.js
│   ├── tables.js
│   ├── documents.js
│   ├── admin.js
│   └── search.js
├── layouts/
│   └── AppLayout.vue
├── components/
│   ├── TopBar.vue
│   ├── SideTree.vue
│   ├── TreeNode.vue
│   ├── PermissionBadge.vue
│   ├── AclPanel.vue
│   ├── ConflictDialog.vue
│   ├── NotificationBell.vue
│   └── EmptyState.vue
├── views/
│   ├── CategoryView.vue
│   ├── TableView.vue
│   ├── TableDesigner.vue
│   ├── DocumentView.vue
│   ├── SearchView.vue
│   ├── RecycleBinView.vue
│   ├── AuditLogView.vue
│   ├── AdminUsersView.vue
│   └── AdminGroupsView.vue
├── store/
│   ├── tree.js
│   ├── table.js
│   ├── document.js
│   └── notification.js
└── router/index.js
```

---

### Task 1: API 客户端与路由骨架

**Files:**
- Create: `frontend/src/api/client.js`
- Create: `frontend/src/api/nodes.js`
- Create: `frontend/src/api/tables.js`
- Create: `frontend/src/api/documents.js`
- Create: `frontend/src/api/admin.js`
- Create: `frontend/src/api/search.js`
- Modify: `frontend/src/main.js`
- Modify: `frontend/src/router/index.js`
- Modify: `frontend/package.json`

**Interfaces:**
- Produces: `client`（axios 实例，baseURL `/api`，自动带 Bearer）
- Produces: `nodesApi.tree()/detail(id)/create(payload)/update(id, payload)/remove(id)/acl(id)/grantAcl(id, payload)/revokeAcl(id, params)/explain(id)/restricted()`
- Produces: `tablesApi.create/get/update/remove/rows/createRow/updateRow/deleteRow/importPreview/importNew/importRows/exportUrl/attachments/uploadAttachment/deleteAttachment`
- Produces: `documentsApi.create/get/update/remove/uploadVersion/downloadUrl/previewUrl/rollback/saveContent`

- [ ] **Step 1: 安装前端依赖**

```powershell
cd D:\Mytools\Code_editor\All_code_project\other\DS-System\frontend
npm install pdfjs-dist mammoth
```

- [ ] **Step 2: 实现 axios 客户端**

`frontend/src/api/client.js`：

```javascript
import axios from 'axios'

// 创建统一 axios 实例，所有请求走 /api 前缀
const client = axios.create({
  baseURL: '/api',
  timeout: 60000,
})

// 请求拦截器：自动附加 JWT
client.interceptors.request.use((config) => {
  const token = localStorage.getItem('token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// 响应拦截器：401 清理登录态并跳转登录
client.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response && error.response.status === 401) {
      localStorage.removeItem('token')
      localStorage.removeItem('user')
      if (!window.location.pathname.startsWith('/login')) {
        window.location.href = '/login'
      }
    }
    return Promise.reject(error)
  }
)

// 把后端错误转换为可直接展示的文案
export function errorMessage(error, fallback = '操作失败') {
  return error?.response?.data?.error || fallback
}

export default client
```

- [ ] **Step 3: 实现各域 API 封装**

`frontend/src/api/nodes.js`：

```javascript
import client from './client'

export const nodesApi = {
  // 获取当前用户可见树
  tree: () => client.get('/nodes/tree'),
  // 获取节点详情
  detail: (id) => client.get(`/nodes/${id}`),
  // 获取直接子节点
  children: (id) => client.get(`/nodes/${id}/children`),
  // 新建分类
  create: (payload) => client.post('/nodes', payload),
  // 重命名 / 移动 / 排序 / 保密
  update: (id, payload) => client.put(`/nodes/${id}`, payload),
  // 软删除
  remove: (id) => client.delete(`/nodes/${id}`),
  // 直接授权列表
  acl: (id) => client.get(`/nodes/${id}/acl`),
  // 新增或更新授权
  grantAcl: (id, payload) => client.post(`/nodes/${id}/acl`, payload),
  // 撤销授权
  revokeAcl: (id, params) => client.delete(`/nodes/${id}/acl`, { params }),
  // 权限解释
  explain: (id) => client.get(`/nodes/${id}/acl/explain`),
  // 授权面板
  aclPanel: (id) => client.get(`/nodes/${id}/acl/panel`),
  // 受限节点
  restricted: () => client.get('/nodes/restricted'),
  // 申请访问
  requestAccess: (id, reason) =>
    client.post(`/nodes/${id}/access-requests`, { reason }),
}
```

`frontend/src/api/tables.js`：

```javascript
import client from './client'

export const tablesApi = {
  // 字段设计器建表
  create: (payload) => client.post('/tables', payload),
  // 表元数据
  get: (id) => client.get(`/tables/${id}`),
  // 改结构
  update: (id, payload) => client.put(`/tables/${id}`, payload),
  // 软删除
  remove: (id) => client.delete(`/tables/${id}`),
  // 行列表
  rows: (id, params) => client.get(`/tables/${id}/rows`, { params }),
  // 新增行
  createRow: (id, values) => client.post(`/tables/${id}/rows`, { values }),
  // 更新行
  updateRow: (id, rowId, payload) =>
    client.put(`/tables/${id}/rows/${rowId}`, payload),
  // 删除行
  deleteRow: (id, rowId) => client.delete(`/tables/${id}/rows/${rowId}`),
  // 导入预览
  importPreview: (file) => {
    const form = new FormData()
    form.append('file', file)
    return client.post('/tables/import?mode=preview', form)
  },
  // 导入建表
  importNew: (file, parentId, displayName) => {
    const form = new FormData()
    form.append('file', file)
    form.append('parent_id', parentId)
    form.append('display_name', displayName)
    return client.post('/tables/import', form)
  },
  // 向已有表导入
  importRows: (id, file, allowDuplicates = false) => {
    const form = new FormData()
    form.append('file', file)
    form.append('allow_duplicates', String(allowDuplicates))
    return client.post(`/tables/${id}/rows/import`, form)
  },
  // 导出地址（下载走浏览器）
  exportUrl: (id, params) => {
    const query = new URLSearchParams(params).toString()
    return `/api/tables/${id}/export?${query}`
  },
  // 行附件列表
  attachments: (id, rowId) =>
    client.get(`/tables/${id}/rows/${rowId}/attachments`),
  // 上传附件
  uploadAttachment: (id, rowId, fieldId, file) => {
    const form = new FormData()
    form.append('field_id', fieldId)
    form.append('file', file)
    return client.post(`/tables/${id}/rows/${rowId}/attachments`, form)
  },
  // 删除附件
  deleteAttachment: (id, rowId, attachmentId) =>
    client.delete(`/tables/${id}/rows/${rowId}/attachments/${attachmentId}`),
}
```

`frontend/src/api/documents.js`：

```javascript
import client from './client'

export const documentsApi = {
  // 新建文档 + 首个版本
  create: (parentId, title, file, description = '') => {
    const form = new FormData()
    form.append('parent_id', parentId)
    form.append('title', title)
    form.append('description', description)
    form.append('file', file)
    return client.post('/documents', form)
  },
  // 文档详情
  get: (id) => client.get(`/documents/${id}`),
  // 改标题/说明
  update: (id, payload) => client.put(`/documents/${id}`, payload),
  // 软删除
  remove: (id) => client.delete(`/documents/${id}`),
  // 上传新版本
  uploadVersion: (id, file) => {
    const form = new FormData()
    form.append('file', file)
    return client.post(`/documents/${id}/versions`, form)
  },
  // 下载地址
  downloadUrl: (id, versionId) =>
    `/api/documents/${id}/versions/${versionId}/download`,
  // 预览地址
  previewUrl: (id, versionId) =>
    `/api/documents/${id}/versions/${versionId}/preview`,
  // 回滚
  rollback: (id, versionId) =>
    client.post(`/documents/${id}/versions/${versionId}/rollback`),
  // 内置编辑保存
  saveContent: (id, content) =>
    client.put(`/documents/${id}/content`, { content }),
}
```

`frontend/src/api/admin.js`：

```javascript
import client from './client'

export const adminApi = {
  // 用户列表
  users: () => client.get('/admin/users'),
  // 创建用户
  createUser: (payload) => client.post('/admin/users', payload),
  // 审核/停用/重置密码
  updateUser: (id, payload) => client.put(`/admin/users/${id}`, payload),
  // 组列表
  groups: () => client.get('/admin/groups'),
  // 创建组
  createGroup: (payload) => client.post('/admin/groups', payload),
  // 改组或成员
  updateGroup: (id, payload) => client.put(`/admin/groups/${id}`, payload),
  // 删除组
  removeGroup: (id) => client.delete(`/admin/groups/${id}`),
  // 审计日志
  auditLogs: (params) => client.get('/admin/audit-logs', { params }),
  // 待审申请
  pendingRequests: (params) =>
    client.get('/admin/access-requests', { params }),
  // 审批
  reviewRequest: (id, payload) =>
    client.post(`/admin/access-requests/${id}/review`, payload),
  // 回收站
  recycleBin: (params) => client.get('/recycle-bin', { params }),
  // 恢复
  restore: (batchId) => client.post(`/recycle-bin/${batchId}/restore`),
  // 彻底删除
  purge: (batchId, confirmName) =>
    client.delete(`/recycle-bin/${batchId}`, {
      data: { confirm_name: confirmName },
    }),
  // 立即备份
  backup: () => client.post('/admin/backup'),
}
```

`frontend/src/api/search.js`：

```javascript
import client from './client'

export const searchApi = {
  // 全局搜索
  query: (keyword, limit = 20) =>
    client.get('/search', { params: { q: keyword, limit } }),
}
```

- [ ] **Step 4: 替换 main.js 为使用统一客户端**

`frontend/src/main.js`：

```javascript
import { createApp } from 'vue'
import './style.css'
import App from './App.vue'
import router from './router'
import pinia from './store'

// 创建并挂载应用
createApp(App).use(router).use(pinia).mount('#app')
```

- [ ] **Step 5: 重写路由**

`frontend/src/router/index.js`：

```javascript
import { createRouter, createWebHistory } from 'vue-router'
import LoginView from '../views/LoginView.vue'
import RegisterView from '../views/RegisterView.vue'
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

// 路由表：登录注册独立，其余全部挂到主框架
const routes = [
  { path: '/login', name: 'login', component: LoginView },
  { path: '/register', name: 'register', component: RegisterView },
  {
    path: '/',
    component: AppLayout,
    meta: { requiresAuth: true },
    children: [
      { path: '', redirect: '/category/root' },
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
      { path: 'recycle-bin', name: 'recycleBin', component: RecycleBinView },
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
  if (to.meta.requiresAdmin) {
    const user = JSON.parse(localStorage.getItem('user') || 'null')
    if (!user || user.role !== 'admin') {
      return { name: 'category', params: { nodeId: 'root' } }
    }
  }
  return true
})

export default router
```

- [ ] **Step 6: 编译验证**

```powershell
npm run build
```

预期：编译失败，提示缺少 `AppLayout.vue` 等组件。这是下一步要创建的，记录为预期失败。

---

### Task 2: 主框架、顶栏与分类树

**Files:**
- Create: `frontend/src/layouts/AppLayout.vue`
- Create: `frontend/src/components/TopBar.vue`
- Create: `frontend/src/components/SideTree.vue`
- Create: `frontend/src/components/TreeNode.vue`
- Create: `frontend/src/components/PermissionBadge.vue`
- Create: `frontend/src/components/EmptyState.vue`
- Create: `frontend/src/store/tree.js`
- Modify: `frontend/src/App.vue`

**Interfaces:**
- Produces: `useTreeStore()`，含 `tree`、`loading`、`expanded`、`load()`、`toggle(id)`、`refresh()`
- Produces: `PermissionBadge` 组件，props `permission`、`restricted`
- Produces: `AppLayout` 提供左侧树 + 右侧 `<router-view>`

- [ ] **Step 1: 实现树 store**

`frontend/src/store/tree.js`：

```javascript
import { defineStore } from 'pinia'
import { nodesApi } from '../api/nodes'

// 分类树状态：一次拉取整棵可见树，展开状态存本地
export const useTreeStore = defineStore('tree', {
  state: () => ({
    tree: [],
    loading: false,
    expanded: JSON.parse(localStorage.getItem('treeExpanded') || '[]'),
  }),
  actions: {
    // 加载当前用户可见树
    async load() {
      this.loading = true
      try {
        const response = await nodesApi.tree()
        this.tree = response.data.tree
      } finally {
        this.loading = false
      }
    },
    // 切换展开状态并持久化
    toggle(nodeId) {
      const index = this.expanded.indexOf(nodeId)
      if (index >= 0) {
        this.expanded.splice(index, 1)
      } else {
        this.expanded.push(nodeId)
      }
      localStorage.setItem('treeExpanded', JSON.stringify(this.expanded))
    },
    // 重新加载树
    async refresh() {
      await this.load()
    },
  },
})
```

- [ ] **Step 2: 实现权限徽标与空状态**

`frontend/src/components/PermissionBadge.vue`：

```vue
<template>
  <span v-if="restricted" class="badge bg-slate-100 text-slate-500">受限</span>
  <span v-else-if="permission" :class="['badge', tone]">{{ label }}</span>
</template>

<script setup>
import { computed } from 'vue'

// 权限徽标：三档权限与受限状态
const props = defineProps({
  permission: { type: String, default: null },
  restricted: { type: Boolean, default: false },
})

const label = computed(() => ({
  view: '只读',
  edit: '可编辑',
  manage: '可管理',
}[props.permission] || ''))

const tone = computed(() => ({
  view: 'bg-info-100 text-info-700',
  edit: 'bg-warning-100 text-warning-700',
  manage: 'bg-success-100 text-success-700',
}[props.permission] || 'bg-slate-100 text-slate-500'))
</script>

<style scoped>
.badge {
  display: inline-flex;
  align-items: center;
  padding: 0 6px;
  height: 18px;
  border-radius: 4px;
  font-size: 11px;
  line-height: 1;
  white-space: nowrap;
}
</style>
```

`frontend/src/components/EmptyState.vue`：

```vue
<template>
  <div class="flex flex-col items-center justify-center py-16 text-slate-400">
    <svg class="w-12 h-12 mb-3" fill="none" stroke="currentColor" viewBox="0 0 24 24">
      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5"
        d="M3 7a2 2 0 012-2h4l2 2h8a2 2 0 012 2v9a2 2 0 01-2 2H5a2 2 0 01-2-2V7z" />
    </svg>
    <p class="text-sm">{{ text }}</p>
    <slot />
  </div>
</template>

<script setup>
// 通用空状态占位
defineProps({ text: { type: String, default: '暂无内容' } })
</script>
```

- [ ] **Step 3: 实现树节点组件**

`frontend/src/components/TreeNode.vue`：

```vue
<template>
  <div>
    <div
      class="group flex items-center gap-1 rounded-md px-2 py-1.5 cursor-pointer hover:bg-slate-100"
      :class="{ 'bg-primary-50 text-primary-700': active }"
      :style="{ paddingLeft: `${depth * 12 + 8}px` }"
      @click="onClick"
    >
      <button
        v-if="node.node_type === 'category' && node.children?.length"
        class="w-4 h-4 text-slate-400"
        @click.stop="$emit('toggle', node.id)"
      >
        <svg v-if="expanded" class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 9l-7 7-7-7" />
        </svg>
        <svg v-else class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7" />
        </svg>
      </button>
      <span v-else class="w-4"></span>

      <span class="text-sm" :class="node.restricted ? 'text-slate-400' : ''">
        {{ node.name }}
      </span>
      <PermissionBadge
        v-if="node.permission || node.restricted"
        :permission="node.permission"
        :restricted="node.restricted"
      />
    </div>

    <div v-if="expanded && node.children?.length">
      <TreeNode
        v-for="child in node.children"
        :key="child.id"
        :node="child"
        :depth="depth + 1"
        :active-id="activeId"
        :expanded-ids="expandedIds"
        @open="$emit('open', $event)"
        @toggle="$emit('toggle', $event)"
        @request="$emit('request', $event)"
      />
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import PermissionBadge from './PermissionBadge.vue'

// 递归树节点：受限节点只显示名称与申请入口
const props = defineProps({
  node: { type: Object, required: true },
  depth: { type: Number, default: 0 },
  activeId: { type: [String, Number], default: null },
  expandedIds: { type: Array, default: () => [] },
})
const emit = defineEmits(['open', 'toggle', 'request'])

const expanded = computed(() => props.expandedIds.includes(props.node.id))
const active = computed(() => String(props.activeId) === String(props.node.id))

// 点击节点：受限节点弹申请，其余打开内容
function onClick() {
  if (props.node.restricted) {
    emit('request', props.node)
    return
  }
  emit('open', props.node)
}
</script>
```

- [ ] **Step 4: 实现侧树与顶栏**

`frontend/src/components/SideTree.vue`：

```vue
<template>
  <aside class="w-72 shrink-0 border-r border-slate-200 bg-white overflow-y-auto">
    <div class="p-3 flex items-center justify-between border-b border-slate-100">
      <span class="text-sm font-semibold text-slate-700">资料分类</span>
      <button
        class="text-xs text-primary-600 hover:text-primary-800"
        @click="$emit('create-root')"
      >
        + 新建分类
      </button>
    </div>

    <div v-if="treeStore.loading" class="p-4 text-sm text-slate-400">加载中…</div>
    <EmptyState v-else-if="!treeStore.tree.length" text="还没有任何分类" />
    <div v-else class="p-2">
      <TreeNode
        v-for="node in treeStore.tree"
        :key="node.id"
        :node="node"
        :active-id="activeId"
        :expanded-ids="treeStore.expanded"
        @open="$emit('open', $event)"
        @toggle="treeStore.toggle"
        @request="$emit('request', $event)"
      />
    </div>
  </aside>
</template>

<script setup>
import { useTreeStore } from '../store/tree'
import TreeNode from './TreeNode.vue'
import EmptyState from './EmptyState.vue'

// 侧边分类树容器
defineProps({ activeId: { type: [String, Number], default: null } })
defineEmits(['open', 'request', 'create-root'])
const treeStore = useTreeStore()
</script>
```

`frontend/src/components/TopBar.vue`：

```vue
<template>
  <header class="h-14 shrink-0 border-b border-slate-200 bg-white flex items-center gap-4 px-4">
    <router-link to="/" class="font-bold text-primary-700">DS 资料库</router-link>

    <div class="flex-1 max-w-xl relative">
      <input
        v-model="keyword"
        class="w-full rounded-md border border-slate-200 px-3 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-primary-200"
        placeholder="搜索分类、表格内容、文档正文…"
        @keyup.enter="submit"
      />
    </div>

    <NotificationBell />

    <div class="relative group">
      <button class="text-sm text-slate-600 hover:text-primary-700">
        {{ auth.user?.username }}
      </button>
      <div class="absolute right-0 top-full mt-2 w-40 rounded-md border border-slate-200 bg-white shadow-lg opacity-0 invisible group-hover:opacity-100 group-hover:visible">
        <router-link
          v-if="auth.isAdmin"
          to="/admin/users"
          class="block px-3 py-2 text-sm hover:bg-slate-50"
        >
          用户管理
        </router-link>
        <router-link
          v-if="auth.isAdmin"
          to="/admin/audit"
          class="block px-3 py-2 text-sm hover:bg-slate-50"
        >
          审计日志
        </router-link>
        <router-link to="/recycle-bin" class="block px-3 py-2 text-sm hover:bg-slate-50">
          回收站
        </router-link>
        <button class="w-full text-left px-3 py-2 text-sm text-danger-600 hover:bg-slate-50" @click="logout">
          登出
        </button>
      </div>
    </div>
  </header>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../store/auth'
import NotificationBell from './NotificationBell.vue'

// 顶栏：搜索、通知、用户菜单
const router = useRouter()
const auth = useAuthStore()
const keyword = ref('')

// 提交搜索
function submit() {
  if (!keyword.value.trim()) return
  router.push({ name: 'search', query: { q: keyword.value.trim() } })
}

// 登出并回登录页
async function logout() {
  await auth.logout()
  router.push('/login')
}
</script>
```

- [ ] **Step 5: 实现主框架并精简 App.vue**

`frontend/src/layouts/AppLayout.vue`：

```vue
<template>
  <div class="h-screen flex flex-col bg-slate-50">
    <TopBar />
    <div class="flex flex-1 min-h-0">
      <SideTree
        :active-id="activeNodeId"
        @open="openNode"
        @request="requestAccess"
        @create-root="createRootCategory"
      />
      <main class="flex-1 min-w-0 overflow-y-auto p-6">
        <router-view />
      </main>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import TopBar from '../components/TopBar.vue'
import SideTree from '../components/SideTree.vue'
import { useTreeStore } from '../store/tree'
import { nodesApi } from '../api/nodes'
import { errorMessage } from '../api/client'

// 主框架：固定顶栏 + 侧树 + 内容区
const route = useRoute()
const router = useRouter()
const treeStore = useTreeStore()

const activeNodeId = computed(() => route.params.nodeId || null)

onMounted(() => {
  treeStore.load().catch((error) => window.alert(errorMessage(error, '加载分类树失败')))
})

// 打开节点：分类/表/文档分别跳转
function openNode(node) {
  if (node.node_type === 'category') {
    router.push({ name: 'category', params: { nodeId: node.id } })
  } else if (node.node_type === 'table') {
    router.push({ name: 'table', params: { tableId: node.id } })
  } else if (node.node_type === 'document') {
    router.push({ name: 'document', params: { documentId: node.id } })
  }
}

// 受限节点申请访问
async function requestAccess(node) {
  const reason = window.prompt(`申请访问“${node.name}”的理由：`)
  if (!reason) return
  try {
    await nodesApi.requestAccess(node.id, reason)
    window.alert('申请已提交，等待审批')
  } catch (error) {
    window.alert(errorMessage(error))
  }
}

// 新建根分类
async function createRootCategory() {
  const name = window.prompt('新建根分类名称：')
  if (!name) return
  try {
    await nodesApi.create({ parent_id: null, node_type: 'category', name })
    await treeStore.refresh()
  } catch (error) {
    window.alert(errorMessage(error))
  }
}
</script>
```

`frontend/src/App.vue` 整体替换为：

```vue
<template>
  <router-view />
</template>

<script setup>
// 根组件只承载路由，布局由 AppLayout 负责
</script>
```

- [ ] **Step 6: 补通知组件占位**

`frontend/src/components/NotificationBell.vue`（Task 4 会补全逻辑）：

```vue
<template>
  <button class="relative text-slate-500 hover:text-primary-700" @click="toggle">
    <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
        d="M15 17h5l-1.4-1.4A2 2 0 0118 14.2V11a6 6 0 10-12 0v3.2a2 2 0 01-.6 1.4L4 17h5m6 0a3 3 0 11-6 0" />
    </svg>
    <span
      v-if="unread > 0"
      class="absolute -top-1 -right-1 min-w-4 h-4 rounded-full bg-danger-500 text-white text-[10px] leading-4 text-center px-1"
    >
      {{ unread > 99 ? '99+' : unread }}
    </span>
  </button>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import client from '../api/client'

// 通知铃铛：只负责未读数与跳转，列表在 Task 4 完整实现
const unread = ref(0)

// 拉取未读数
async function refresh() {
  try {
    const response = await client.get('/notifications', { params: { page_size: 1 } })
    unread.value = response.data.unread
  } catch (error) {
    unread.value = 0
  }
}

// 打开通知页
function toggle() {
  window.location.href = '/notifications'
}

onMounted(refresh)
</script>
```

- [ ] **Step 7: 编译验证**

```powershell
npm run build
```

预期：仍会因缺少 `CategoryView.vue` 等视图报错，记录为预期失败，继续下一任务。

---

### Task 3: 分类页与建表/上传入口

**Files:**
- Create: `frontend/src/views/CategoryView.vue`
- Create: `frontend/src/components/ConflictDialog.vue`

**Interfaces:**
- Consumes: `nodesApi.detail`、`nodesApi.create`、`nodesApi.update`、`nodesApi.remove`、`tablesApi.create`、`tablesApi.importPreview`、`tablesApi.importNew`、`documentsApi.create`
- Produces: 分类页混排列表、类型筛选、建表向导、上传文档、重命名/删除/保密开关

- [ ] **Step 1: 实现冲突弹窗**

`frontend/src/components/ConflictDialog.vue`：

```vue
<template>
  <div v-if="visible" class="fixed inset-0 z-50 flex items-center justify-center bg-black/30">
    <div class="w-[420px] rounded-lg bg-white p-5 shadow-xl">
      <h3 class="text-base font-semibold text-slate-800">记录已被修改</h3>
      <p class="mt-2 text-sm text-slate-600">{{ message }}</p>
      <div class="mt-5 flex justify-end gap-2">
        <button class="btn-secondary" @click="$emit('reload')">重新加载</button>
        <button class="btn-danger" @click="$emit('overwrite')">覆盖</button>
      </div>
    </div>
  </div>
</template>

<script setup>
// 乐观锁冲突弹窗：覆盖或重新加载
defineProps({
  visible: { type: Boolean, default: false },
  message: { type: String, default: '' },
})
defineEmits(['overwrite', 'reload'])
</script>

<style scoped>
.btn-secondary {
  padding: 6px 14px;
  border-radius: 6px;
  border: 1px solid #e2e8f0;
  font-size: 13px;
}
.btn-danger {
  padding: 6px 14px;
  border-radius: 6px;
  background: #dc2626;
  color: #fff;
  font-size: 13px;
}
</style>
```

- [ ] **Step 2: 实现分类页**

`frontend/src/views/CategoryView.vue`：

```vue
<template>
  <div class="space-y-4">
    <div class="flex items-start justify-between gap-4">
      <div>
        <h1 class="text-xl font-semibold text-slate-800">{{ node?.name || '分类' }}</h1>
        <p class="mt-1 text-sm text-slate-500">
          {{ node?.node_type === 'category' ? '分类内容' : '节点详情' }}
          <PermissionBadge :permission="node?.permission" :restricted="node?.restricted" />
        </p>
      </div>
      <div class="flex flex-wrap gap-2">
        <template v-if="isRoot">
          <button class="btn-primary" @click="createRootCategory">新建根分类</button>
        </template>
        <template v-else>
          <button v-if="canManage" class="btn-primary" @click="createSubCategory">新建子分类</button>
          <button v-if="canManage" class="btn-secondary" @click="openTableWizard">新建资料表</button>
          <button v-if="canManage" class="btn-secondary" @click="uploadDocument">上传文档</button>
          <button v-if="canManage" class="btn-secondary" @click="renameNode">重命名</button>
          <button v-if="canManage" class="btn-danger" @click="deleteNode">删除</button>
        </template>
      </div>
    </div>

    <div class="flex items-center gap-3 text-sm">
      <button
        v-for="option in filters"
        :key="option.value"
        :class="['tab', filter === option.value ? 'tab-active' : '']"
        @click="filter = option.value"
      >
        {{ option.label }}
      </button>
      <span class="ml-auto text-slate-400">{{ filteredChildren.length }} 项</span>
    </div>

    <div v-if="loading" class="py-10 text-center text-sm text-slate-400">加载中…</div>
    <EmptyState v-else-if="!filteredChildren.length" text="该分类下还没有内容" />
    <div v-else class="divide-y divide-slate-100 rounded-lg border border-slate-200 bg-white">
      <div
        v-for="child in filteredChildren"
        :key="child.id"
        class="flex items-center gap-3 px-4 py-3 hover:bg-slate-50"
      >
        <span class="text-lg">{{ iconOf(child) }}</span>
        <button class="flex-1 text-left" @click="openChild(child)">
          <span class="text-sm text-slate-800">{{ child.name }}</span>
          <span v-if="child.node_type === 'document'" class="ml-2 text-xs text-slate-400">
            {{ child.created_at?.slice(0, 10) }}
          </span>
        </button>
        <PermissionBadge :permission="child.permission" :restricted="child.restricted" />
        <button
          v-if="canManage"
          class="text-xs text-slate-400 hover:text-danger-600"
          @click="removeChild(child)"
        >
          删除
        </button>
      </div>
    </div>

    <!-- 建表向导 -->
    <div v-if="wizard.visible" class="fixed inset-0 z-40 flex items-center justify-center bg-black/30">
      <div class="w-[560px] max-h-[80vh] overflow-y-auto rounded-lg bg-white p-5 shadow-xl">
        <h3 class="text-base font-semibold">新建资料表</h3>
        <label class="mt-4 block text-sm text-slate-600">表显示名</label>
        <input v-model="wizard.name" class="input mt-1" />
        <div class="mt-3 flex items-center gap-2 text-sm">
          <button class="tab" :class="{ 'tab-active': wizard.mode === 'design' }" @click="wizard.mode = 'design'">
            字段设计器
          </button>
          <button class="tab" :class="{ 'tab-active': wizard.mode === 'import' }" @click="wizard.mode = 'import'">
            Excel/CSV 导入
          </button>
        </div>

        <div v-if="wizard.mode === 'design'" class="mt-4 space-y-2">
          <div v-for="(field, index) in wizard.fields" :key="index" class="flex gap-2">
            <input v-model="field.display_name" class="input flex-1" placeholder="显示名" />
            <select v-model="field.field_type" class="input w-32">
              <option v-for="type in fieldTypes" :key="type.value" :value="type.value">
                {{ type.label }}
              </option>
            </select>
            <button class="text-slate-400" @click="wizard.fields.splice(index, 1)">✕</button>
          </div>
          <button class="text-sm text-primary-600" @click="addField">+ 添加字段</button>
        </div>

        <div v-else class="mt-4 space-y-2">
          <input type="file" accept=".xlsx,.csv" @change="onPreviewFile" />
          <div v-if="wizard.preview.length" class="rounded border border-slate-200">
            <div
              v-for="(column, index) in wizard.preview"
              :key="index"
              class="flex items-center gap-2 border-b border-slate-100 px-3 py-2 last:border-0"
            >
              <span class="flex-1 text-sm">{{ column.display_name }}</span>
              <select v-model="column.field_type" class="input w-32">
                <option v-for="type in fieldTypes" :key="type.value" :value="type.value">
                  {{ type.label }}
                </option>
              </select>
            </div>
          </div>
        </div>

        <div class="mt-5 flex justify-end gap-2">
          <button class="btn-secondary" @click="wizard.visible = false">取消</button>
          <button class="btn-primary" :disabled="wizard.saving" @click="submitWizard">
            {{ wizard.saving ? '创建中…' : '创建' }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { nodesApi } from '../api/nodes'
import { tablesApi } from '../api/tables'
import { documentsApi } from '../api/documents'
import { errorMessage } from '../api/client'
import { useTreeStore } from '../store/tree'
import PermissionBadge from '../components/PermissionBadge.vue'
import EmptyState from '../components/EmptyState.vue'

// 分类页：混排展示子分类、资料表与文档，并提供新建入口
const route = useRoute()
const router = useRouter()
const treeStore = useTreeStore()
const node = ref(null)
const loading = ref(false)
const filter = ref('all')

const filters = [
  { value: 'all', label: '全部' },
  { value: 'category', label: '只看分类' },
  { value: 'table', label: '只看表' },
  { value: 'document', label: '只看文档' },
]

const fieldTypes = [
  { value: 'text', label: '单行文本' },
  { value: 'textarea', label: '多行文本' },
  { value: 'int', label: '整数' },
  { value: 'decimal', label: '小数' },
  { value: 'date', label: '日期' },
  { value: 'datetime', label: '日期时间' },
  { value: 'bool', label: '是否' },
  { value: 'select', label: '下拉选项' },
  { value: 'attachment', label: '附件' },
]

const wizard = reactive({
  visible: false,
  mode: 'design',
  name: '',
  fields: [{ display_name: '', field_type: 'text' }],
  preview: [],
  file: null,
  saving: false,
})

const isRoot = computed(() => route.params.nodeId === 'root')
const canManage = computed(() => !isRoot.value && node.value?.permission === 'manage')
const filteredChildren = computed(() => {
  const children = node.value?.children || []
  return filter.value === 'all'
    ? children
    : children.filter((child) => child.node_type === filter.value)
})

// 加载节点详情与直接子节点；nodeId 为 root 时展示顶层分类
async function load() {
  loading.value = true
  try {
    if (route.params.nodeId === 'root') {
      await treeStore.load()
      node.value = {
        id: null,
        name: '全部资料',
        node_type: 'category',
        permission: 'manage',
        children: treeStore.tree,
      }
    } else {
      const [detailResponse, childResponse] = await Promise.all([
        nodesApi.detail(route.params.nodeId),
        nodesApi.children(route.params.nodeId),
      ])
      node.value = {
        ...detailResponse.data.node,
        children: childResponse.data.children,
      }
    }
  } catch (error) {
    window.alert(errorMessage(error, '加载分类失败'))
  } finally {
    loading.value = false
  }
}

// 节点图标
function iconOf(child) {
  return { category: '📁', table: '📊', document: '📄' }[child.node_type] || '📄'
}

// 打开子节点
function openChild(child) {
  if (child.node_type === 'category') {
    router.push({ name: 'category', params: { nodeId: child.id } })
  } else if (child.node_type === 'table') {
    router.push({ name: 'table', params: { tableId: child.id } })
  } else {
    router.push({ name: 'document', params: { documentId: child.id } })
  }
}

// 新建子分类
async function createSubCategory() {
  const name = window.prompt('子分类名称：')
  if (!name) return
  try {
    await nodesApi.create({ parent_id: node.value.id, node_type: 'category', name })
    await Promise.all([load(), treeStore.refresh()])
  } catch (error) {
    window.alert(errorMessage(error))
  }
}

// 在根层新建分类（仅管理员，由后端校验）
async function createRootCategory() {
  const name = window.prompt('根分类名称：')
  if (!name) return
  try {
    await nodesApi.create({ parent_id: null, node_type: 'category', name })
    await load()
    await treeStore.refresh()
  } catch (error) {
    window.alert(errorMessage(error, '新建失败'))
  }
}

// 打开建表向导
function openTableWizard() {
  if (isRoot.value) {
    window.alert('请先进入具体分类再建表')
    return
  }
  wizard.visible = true
  wizard.mode = 'design'
  wizard.name = ''
  wizard.fields = [{ display_name: '', field_type: 'text' }]
  wizard.preview = []
  wizard.file = null
}

// 追加一个空字段
function addField() {
  wizard.fields.push({ display_name: '', field_type: 'text' })
}

// 选择导入文件并预览类型
async function onPreviewFile(event) {
  const file = event.target.files?.[0]
  if (!file) return
  wizard.file = file
  try {
    const response = await tablesApi.importPreview(file)
    wizard.preview = response.data.columns
    if (!wizard.name) {
      wizard.name = file.name.replace(/\.(xlsx|csv)$/i, '')
    }
  } catch (error) {
    window.alert(errorMessage(error, '文件解析失败'))
  }
}

// 提交建表
async function submitWizard() {
  if (!wizard.name.trim()) {
    window.alert('请填写表显示名')
    return
  }
  wizard.saving = true
  try {
    let response
    if (wizard.mode === 'design') {
      const fields = wizard.fields.filter((field) => field.display_name.trim())
      if (!fields.length) {
        window.alert('至少需要一个字段')
        return
      }
      response = await tablesApi.create({
        parent_id: node.value.id,
        display_name: wizard.name,
        fields,
      })
    } else {
      if (!wizard.file) {
        window.alert('请选择导入文件')
        return
      }
      response = await tablesApi.importNew(wizard.file, node.value.id, wizard.name)
    }
    wizard.visible = false
    await Promise.all([load(), treeStore.refresh()])
    router.push({ name: 'table', params: { tableId: response.data.table.id } })
  } catch (error) {
    window.alert(errorMessage(error, '建表失败'))
  } finally {
    wizard.saving = false
  }
}

// 上传文档
async function uploadDocument() {
  if (isRoot.value) {
    window.alert('请先进入具体分类再上传文档')
    return
  }
  const input = document.createElement('input')
  input.type = 'file'
  input.accept = [
    '.docx', '.pdf', '.txt', '.md', '.jpg', '.jpeg', '.png',
    '.xlsx', '.csv', '.pptx', '.ppt', '.zip', '.rar', '.7z', '.tar', '.gz',
  ].join(',')
  input.onchange = async () => {
    const file = input.files?.[0]
    if (!file) return
    const title = window.prompt('文档标题：', file.name.replace(/\.[^.]+$/, ''))
    if (!title) return
    try {
      const response = await documentsApi.create(node.value.id, title, file)
      await Promise.all([load(), treeStore.refresh()])
      router.push({
        name: 'document',
        params: { documentId: response.data.document.id },
      })
    } catch (error) {
      window.alert(errorMessage(error, '上传失败'))
    }
  }
  input.click()
}

// 重命名当前节点
async function renameNode() {
  const name = window.prompt('新名称：', node.value.name)
  if (!name || name === node.value.name) return
  try {
    await nodesApi.update(node.value.id, { name })
    await Promise.all([load(), treeStore.refresh()])
  } catch (error) {
    window.alert(errorMessage(error))
  }
}

// 删除当前节点
async function deleteNode() {
  if (!window.confirm(`确定删除“${node.value.name}”及其全部子内容？`)) return
  try {
    await nodesApi.remove(node.value.id)
    await treeStore.refresh()
    router.push('/')
  } catch (error) {
    window.alert(errorMessage(error))
  }
}

// 删除子节点
async function removeChild(child) {
  if (!window.confirm(`确定删除“${child.name}”？`)) return
  try {
    await nodesApi.remove(child.id)
    await Promise.all([load(), treeStore.refresh()])
  } catch (error) {
    window.alert(errorMessage(error))
  }
}

watch(() => route.params.nodeId, load)
onMounted(load)
</script>

<style scoped>
.input {
  border: 1px solid #e2e8f0;
  border-radius: 6px;
  padding: 6px 10px;
  font-size: 13px;
  outline: none;
}
.btn-primary {
  padding: 6px 14px;
  border-radius: 6px;
  background: #2563eb;
  color: #fff;
  font-size: 13px;
}
.btn-secondary {
  padding: 6px 14px;
  border-radius: 6px;
  border: 1px solid #e2e8f0;
  font-size: 13px;
}
.btn-danger {
  padding: 6px 14px;
  border-radius: 6px;
  background: #dc2626;
  color: #fff;
  font-size: 13px;
}
.tab {
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 12px;
  color: #64748b;
}
.tab-active {
  background: #dbeafe;
  color: #1d4ed8;
}
</style>
```

- [ ] **Step 3: 编译验证**

```powershell
npm run build
```

预期：仍缺少 `TableView.vue` 等视图，记录为预期失败。

---

### Task 4: 表数据页与字段设计页

**Files:**
- Create: `frontend/src/store/table.js`
- Create: `frontend/src/views/TableView.vue`
- Create: `frontend/src/views/TableDesigner.vue`

**Interfaces:**
- Consumes: `tablesApi` 全部方法、`ConflictDialog`
- Produces: 表格分页/排序/搜索、行编辑抽屉、附件上传、导入导出、结构设计

- [ ] **Step 1: 实现表 store**

`frontend/src/store/table.js`：

```javascript
import { defineStore } from 'pinia'
import { tablesApi } from '../api/tables'

// 单表状态：元数据、行、分页与筛选条件
export const useTableStore = defineStore('table', {
  state: () => ({
    meta: null,
    rows: [],
    total: 0,
    page: 1,
    pageSize: 50,
    filters: {},
    sortBy: null,
    sortDir: 'asc',
    loading: false,
  }),
  actions: {
    // 加载元数据
    async loadMeta(tableId) {
      const response = await tablesApi.get(tableId)
      this.meta = response.data.table
    },
    // 加载当前页数据
    async loadRows(tableId) {
      this.loading = true
      try {
        const response = await tablesApi.rows(tableId, {
          page: this.page,
          page_size: this.pageSize,
          sort_by: this.sortBy || undefined,
          sort_dir: this.sortDir,
          ...this.filters,
        })
        this.rows = response.data.rows
        this.total = response.data.total
      } finally {
        this.loading = false
      }
    },
    // 切换页码
    async goPage(tableId, page) {
      this.page = page
      await this.loadRows(tableId)
    },
    // 更新筛选并回到第一页
    async applyFilters(tableId, filters) {
      this.filters = filters
      this.page = 1
      await this.loadRows(tableId)
    },
  },
})
```

- [ ] **Step 2: 实现表数据页**

`frontend/src/views/TableView.vue`：

```vue
<template>
  <div class="space-y-4">
    <div class="flex items-start justify-between gap-4">
      <div>
        <h1 class="text-xl font-semibold text-slate-800">{{ store.meta?.display_name }}</h1>
        <p class="mt-1 text-sm text-slate-500">
          共 {{ store.total }} 行
          <span v-if="store.total > 50000" class="text-warning-600">（建议增加筛选条件）</span>
        </p>
      </div>
      <div class="flex flex-wrap gap-2">
        <button v-if="canEdit" class="btn-primary" @click="openEditor()">新增行</button>
        <button v-if="canManage" class="btn-secondary" @click="goDesigner">字段设计</button>
        <button class="btn-secondary" @click="exportData(false)">导出 Excel</button>
        <button class="btn-secondary" @click="exportData(true)">导出含附件</button>
        <label v-if="canEdit" class="btn-secondary cursor-pointer">
          导入
          <input type="file" accept=".xlsx,.csv" class="hidden" @change="onImport" />
        </label>
      </div>
    </div>

    <div class="flex flex-wrap gap-2">
      <input
        v-for="field in searchableFields"
        :key="field.name"
        v-model="filterInputs[field.name]"
        class="input w-44"
        :placeholder="`筛选${field.display_name}`"
        @keyup.enter="applyFilters"
      />
      <button class="btn-secondary" @click="applyFilters">筛选</button>
      <button class="btn-secondary" @click="clearFilters">清空</button>
    </div>

    <div v-if="store.loading" class="py-10 text-center text-sm text-slate-400">加载中…</div>
    <EmptyState v-else-if="!store.rows.length" text="暂无数据" />
    <div v-else class="overflow-x-auto rounded-lg border border-slate-200 bg-white">
      <table class="min-w-full text-sm">
        <thead class="bg-slate-50 text-slate-500">
          <tr>
            <th
              v-for="field in store.meta.fields"
              :key="field.name"
              class="cursor-pointer whitespace-nowrap px-3 py-2 text-left font-medium"
              @click="sortBy(field.name)"
            >
              {{ field.display_name }}
              <span v-if="store.sortBy === field.name">{{ store.sortDir === 'asc' ? '↑' : '↓' }}</span>
            </th>
            <th v-if="canEdit" class="px-3 py-2 text-right font-medium">操作</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-slate-100">
          <tr v-for="row in store.rows" :key="row.id" class="hover:bg-slate-50">
            <td v-for="field in store.meta.fields" :key="field.name" class="px-3 py-2">
              <template v-if="field.field_type === 'attachment'">
                <button class="text-primary-600" @click="openAttachments(row, field)">
                  {{ (row[field.name] || []).length }} 个附件
                </button>
              </template>
              <template v-else-if="field.field_type === 'bool'">
                {{ row[field.name] === true ? '是' : row[field.name] === false ? '否' : '' }}
              </template>
              <template v-else>
                {{ row[field.name] }}
              </template>
            </td>
            <td v-if="canEdit" class="px-3 py-2 text-right">
              <button class="text-xs text-primary-600" @click="openEditor(row)">编辑</button>
              <button class="ml-3 text-xs text-danger-600" @click="removeRow(row)">删除</button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <div class="flex items-center justify-end gap-2 text-sm">
      <button class="btn-secondary" :disabled="store.page <= 1" @click="store.goPage(tableId, store.page - 1)">
        上一页
      </button>
      <span class="text-slate-500">
        {{ store.page }} / {{ Math.max(1, Math.ceil(store.total / store.pageSize)) }}
      </span>
      <button
        class="btn-secondary"
        :disabled="store.page * store.pageSize >= store.total"
        @click="store.goPage(tableId, store.page + 1)"
      >
        下一页
      </button>
    </div>

    <!-- 行编辑抽屉 -->
    <div v-if="editor.visible" class="fixed inset-0 z-40 flex justify-end bg-black/20">
      <div class="h-full w-[420px] overflow-y-auto bg-white p-5 shadow-xl">
        <h3 class="text-base font-semibold">{{ editor.row ? '编辑行' : '新增行' }}</h3>
        <div v-for="field in editableFields" :key="field.name" class="mt-3">
          <label class="block text-xs text-slate-500">
            {{ field.display_name }}
            <span v-if="field.is_required" class="text-danger-500">*</span>
          </label>
          <textarea
            v-if="field.field_type === 'textarea'"
            v-model="editor.values[field.name]"
            class="input mt-1 h-20"
          ></textarea>
          <select
            v-else-if="field.field_type === 'select'"
            v-model="editor.values[field.name]"
            class="input mt-1 w-full"
          >
            <option value="">（空）</option>
            <option v-for="option in field.options" :key="option" :value="option">{{ option }}</option>
          </select>
          <select
            v-else-if="field.field_type === 'bool'"
            v-model="editor.values[field.name]"
            class="input mt-1 w-full"
          >
            <option value="">（空）</option>
            <option :value="true">是</option>
            <option :value="false">否</option>
          </select>
          <input
            v-else
            v-model="editor.values[field.name]"
            class="input mt-1 w-full"
            :type="inputType(field.field_type)"
          />
        </div>
        <div class="mt-5 flex justify-end gap-2">
          <button class="btn-secondary" @click="editor.visible = false">取消</button>
          <button class="btn-primary" @click="saveRow">保存</button>
        </div>
      </div>
    </div>

    <!-- 附件面板 -->
    <div v-if="attachmentPanel.visible" class="fixed inset-0 z-40 flex items-center justify-center bg-black/30">
      <div class="w-[480px] rounded-lg bg-white p-5 shadow-xl">
        <h3 class="text-base font-semibold">附件</h3>
        <div class="mt-3 space-y-2">
          <div
            v-for="item in attachmentPanel.items"
            :key="item.id"
            class="flex items-center justify-between rounded border border-slate-200 px-3 py-2 text-sm"
          >
            <span>{{ item.filename }}（{{ Math.round(item.size / 1024) }} KB）</span>
            <button class="text-danger-600" @click="removeAttachment(item)">删除</button>
          </div>
        </div>
        <label class="btn-secondary mt-3 inline-block cursor-pointer">
          上传附件
          <input type="file" class="hidden" @change="uploadAttachment" />
        </label>
        <div class="mt-4 text-right">
          <button class="btn-secondary" @click="attachmentPanel.visible = false">关闭</button>
        </div>
      </div>
    </div>

    <ConflictDialog
      :visible="conflict.visible"
      :message="conflict.message"
      @overwrite="overwrite"
      @reload="reloadAfterConflict"
    />
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { tablesApi } from '../api/tables'
import { errorMessage } from '../api/client'
import { useTableStore } from '../store/table'
import EmptyState from '../components/EmptyState.vue'
import ConflictDialog from '../components/ConflictDialog.vue'

// 表数据页：分页、排序、筛选、行编辑、附件与导入导出
const props = defineProps({ tableId: { type: String, required: true } })
const router = useRouter()
const store = useTableStore()
const filterInputs = reactive({})

const editor = reactive({
  visible: false,
  row: null,
  values: {},
})

const attachmentPanel = reactive({
  visible: false,
  row: null,
  field: null,
  items: [],
})

const conflict = reactive({
  visible: false,
  message: '',
  values: {},
})

const canEdit = computed(() =>
  ['edit', 'manage'].includes(store.meta?.permission || store.meta?.node_permission)
)
const canManage = computed(() => store.meta?.permission === 'manage')
const editableFields = computed(() =>
  (store.meta?.fields || []).filter((field) => field.field_type !== 'attachment')
)
const searchableFields = computed(() =>
  (store.meta?.fields || []).filter((field) =>
    ['text', 'textarea', 'select'].includes(field.field_type)
  )
)

// 加载元数据与第一页
async function load() {
  try {
    await store.loadMeta(props.tableId)
    await store.loadRows(props.tableId)
  } catch (error) {
    window.alert(errorMessage(error, '加载资料表失败'))
  }
}

// 按列排序
function sortBy(name) {
  if (store.sortBy === name) {
    store.sortDir = store.sortDir === 'asc' ? 'desc' : 'asc'
  } else {
    store.sortBy = name
    store.sortDir = 'asc'
  }
  store.loadRows(props.tableId)
}

// 应用筛选
function applyFilters() {
  const filters = Object.fromEntries(
    Object.entries(filterInputs).filter(([, value]) => value)
  )
  store.applyFilters(props.tableId, filters)
}

// 清空筛选
function clearFilters() {
  Object.keys(filterInputs).forEach((key) => delete filterInputs[key])
  store.applyFilters(props.tableId, {})
}

// 打开行编辑器
function openEditor(row = null) {
  editor.row = row
  editor.values = row
    ? Object.fromEntries(
        editableFields.value.map((field) => [field.name, row[field.name]])
      )
    : {}
  editor.visible = true
}

// 输入框类型映射
function inputType(fieldType) {
  return {
    int: 'number',
    decimal: 'number',
    date: 'date',
    datetime: 'datetime-local',
  }[fieldType] || 'text'
}

// 保存行（新增或更新）
async function saveRow() {
  try {
    if (editor.row) {
      await tablesApi.updateRow(props.tableId, editor.row.id, {
        values: editor.values,
        version: editor.row._version,
      })
    } else {
      await tablesApi.createRow(props.tableId, editor.values)
    }
    editor.visible = false
    await store.loadRows(props.tableId)
  } catch (error) {
    if (error.response?.status === 409) {
      conflict.visible = true
      conflict.message = errorMessage(error, '记录已被他人修改')
      conflict.values = { ...editor.values }
      return
    }
    window.alert(errorMessage(error, '保存失败'))
  }
}

// 强制覆盖冲突
async function overwrite() {
  conflict.visible = false
  try {
    await tablesApi.updateRow(props.tableId, editor.row.id, {
      values: conflict.values,
      version: editor.row._version,
      force: true,
    })
    editor.visible = false
    await store.loadRows(props.tableId)
  } catch (error) {
    window.alert(errorMessage(error, '覆盖失败'))
  }
}

// 冲突后重新加载
async function reloadAfterConflict() {
  conflict.visible = false
  editor.visible = false
  await store.loadRows(props.tableId)
}

// 删除行
async function removeRow(row) {
  if (!window.confirm('删除后不可恢复，确定删除该行？')) return
  try {
    await tablesApi.deleteRow(props.tableId, row.id)
    await store.loadRows(props.tableId)
  } catch (error) {
    window.alert(errorMessage(error))
  }
}

// 打开附件面板
async function openAttachments(row, field) {
  const response = await tablesApi.attachments(props.tableId, row.id)
  attachmentPanel.row = row
  attachmentPanel.field = field
  attachmentPanel.items = response.data.attachments[field.id] || []
  attachmentPanel.visible = true
}

// 上传附件
async function uploadAttachment(event) {
  const file = event.target.files?.[0]
  if (!file) return
  try {
    await tablesApi.uploadAttachment(
      props.tableId,
      attachmentPanel.row.id,
      attachmentPanel.field.id,
      file
    )
    await openAttachments(attachmentPanel.row, attachmentPanel.field)
  } catch (error) {
    window.alert(errorMessage(error, '上传失败'))
  }
}

// 删除附件
async function removeAttachment(item) {
  try {
    await tablesApi.deleteAttachment(
      props.tableId,
      attachmentPanel.row.id,
      item.id
    )
    await openAttachments(attachmentPanel.row, attachmentPanel.field)
  } catch (error) {
    window.alert(errorMessage(error))
  }
}

// 导入数据
async function onImport(event) {
  const file = event.target.files?.[0]
  if (!file) return
  try {
    await tablesApi.importRows(props.tableId, file)
    await store.loadRows(props.tableId)
    window.alert('导入成功')
  } catch (error) {
    const detail = error.response?.data?.detail
    if (error.response?.status === 409 && detail?.duplicate_rows) {
      if (window.confirm(`检测到 ${detail.duplicate_rows} 行重复，仍要继续？`)) {
        await tablesApi.importRows(props.tableId, file, true)
        await store.loadRows(props.tableId)
        return
      }
    }
    window.alert(errorMessage(error, '导入失败'))
  }
}

// 导出数据
function exportData(includeAttachments) {
  const params = { format: 'xlsx' }
  if (includeAttachments) params.include_attachments = 'true'
  if (store.sortBy) params.sort_by = store.sortBy
  params.sort_dir = store.sortDir
  Object.assign(params, store.filters)
  window.open(tablesApi.exportUrl(props.tableId, params), '_blank')
}

// 跳转字段设计
function goDesigner() {
  router.push({ name: 'tableDesigner', params: { tableId: props.tableId } })
}

onMounted(load)
</script>

<style scoped>
.input {
  border: 1px solid #e2e8f0;
  border-radius: 6px;
  padding: 6px 10px;
  font-size: 13px;
  outline: none;
}
.btn-primary {
  padding: 6px 14px;
  border-radius: 6px;
  background: #2563eb;
  color: #fff;
  font-size: 13px;
}
.btn-secondary {
  padding: 6px 14px;
  border-radius: 6px;
  border: 1px solid #e2e8f0;
  font-size: 13px;
}
</style>
```

- [ ] **Step 3: 实现字段设计页**

`frontend/src/views/TableDesigner.vue`：

```vue
<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between">
      <div>
        <h1 class="text-xl font-semibold">{{ store.meta?.display_name }}</h1>
        <p class="mt-1 text-sm text-slate-500">结构版本 {{ store.meta?.version }}</p>
      </div>
      <div class="flex gap-2">
        <button class="btn-secondary" @click="addField">添加字段</button>
        <button class="btn-primary" @click="save">保存结构</button>
      </div>
    </div>

    <div class="rounded-lg border border-slate-200 bg-white">
      <div
        v-for="(field, index) in fields"
        :key="field.id || `new-${index}`"
        class="flex flex-wrap items-center gap-2 border-b border-slate-100 px-4 py-3 last:border-0"
      >
        <input v-model="field.display_name" class="input w-44" placeholder="显示名" />
        <select v-model="field.field_type" class="input w-32" :disabled="Boolean(field.id)">
          <option v-for="type in fieldTypes" :key="type.value" :value="type.value">
            {{ type.label }}
          </option>
        </select>
        <label class="flex items-center gap-1 text-xs text-slate-500">
          <input v-model="field.is_required" type="checkbox" /> 必填
        </label>
        <input
          v-if="field.field_type === 'select'"
          v-model="field.optionsText"
          class="input flex-1"
          placeholder="选项用逗号分隔"
        />
        <button
          v-if="field.id"
          class="ml-auto text-xs text-danger-600"
          @click="markDelete(field)"
        >
          删除
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { tablesApi } from '../api/tables'
import { errorMessage } from '../api/client'
import { useTableStore } from '../store/table'

// 字段设计页：加字段、改显示名/类型、软删字段
const props = defineProps({ tableId: { type: String, required: true } })
const store = useTableStore()
const fields = ref([])
const deletedIds = ref([])

const fieldTypes = [
  { value: 'text', label: '单行文本' },
  { value: 'textarea', label: '多行文本' },
  { value: 'int', label: '整数' },
  { value: 'decimal', label: '小数' },
  { value: 'date', label: '日期' },
  { value: 'datetime', label: '日期时间' },
  { value: 'bool', label: '是否' },
  { value: 'select', label: '下拉选项' },
  { value: 'attachment', label: '附件' },
]

// 加载字段
async function load() {
  await store.loadMeta(props.tableId)
  fields.value = store.meta.fields.map((field) => ({
    ...field,
    optionsText: (field.options || []).join(','),
  }))
}

// 追加新字段
function addField() {
  fields.value.push({
    display_name: '',
    field_type: 'text',
    is_required: false,
    optionsText: '',
  })
}

// 标记软删
function markDelete(field) {
  deletedIds.value.push(field.id)
  fields.value = fields.value.filter((item) => item.id !== field.id)
}

// 保存结构变更
async function save() {
  const existing = fields.value.filter((field) => field.id)
  const added = fields.value.filter((field) => !field.id && field.display_name.trim())
  try {
    await tablesApi.update(props.tableId, {
      version: store.meta.version,
      add_fields: added.map((field) => ({
        display_name: field.display_name,
        field_type: field.field_type,
        is_required: field.is_required,
        options: field.field_type === 'select'
          ? field.optionsText.split(',').map((item) => item.trim()).filter(Boolean)
          : [],
      })),
      change_fields: existing.map((field) => ({
        id: field.id,
        display_name: field.display_name,
        is_required: field.is_required,
        options: field.field_type === 'select'
          ? field.optionsText.split(',').map((item) => item.trim()).filter(Boolean)
          : [],
      })),
      delete_field_ids: deletedIds.value,
    })
    deletedIds.value = []
    await load()
    window.alert('结构已保存')
  } catch (error) {
    window.alert(errorMessage(error, '保存结构失败'))
  }
}

onMounted(load)
</script>

<style scoped>
.input {
  border: 1px solid #e2e8f0;
  border-radius: 6px;
  padding: 6px 10px;
  font-size: 13px;
  outline: none;
}
.btn-primary {
  padding: 6px 14px;
  border-radius: 6px;
  background: #2563eb;
  color: #fff;
  font-size: 13px;
}
.btn-secondary {
  padding: 6px 14px;
  border-radius: 6px;
  border: 1px solid #e2e8f0;
  font-size: 13px;
}
</style>
```

- [ ] **Step 4: 编译验证**

```powershell
npm run build
```

预期：仍缺少 `DocumentView.vue` 等视图，记录为预期失败。

---

### Task 5: 文档页、搜索页与通知中心

**Files:**
- Create: `frontend/src/store/document.js`
- Create: `frontend/src/store/notification.js`
- Create: `frontend/src/views/DocumentView.vue`
- Create: `frontend/src/views/SearchView.vue`
- Create: `frontend/src/views/NotificationsView.vue`
- Modify: `frontend/src/components/NotificationBell.vue`
- Modify: `frontend/src/router/index.js`（增加 `/notifications`）

**Interfaces:**
- Consumes: `documentsApi`、`searchApi`、`/notifications`
- Produces: 文档预览/版本/回滚/内置编辑、搜索结果分组、通知列表与已读

- [ ] **Step 1: 实现文档与通知 store**

`frontend/src/store/document.js`：

```javascript
import { defineStore } from 'pinia'
import { documentsApi } from '../api/documents'

// 文档状态：详情、当前预览版本与编辑内容
export const useDocumentStore = defineStore('document', {
  state: () => ({
    document: null,
    selectedVersionId: null,
    content: '',
    loading: false,
  }),
  actions: {
    // 加载文档详情
    async load(documentId) {
      this.loading = true
      try {
        const response = await documentsApi.get(documentId)
        this.document = response.data.document
        this.selectedVersionId = this.document.current_version?.id || null
        this.content = this.document.current_version?.content_text || ''
      } finally {
        this.loading = false
      }
    },
    // 选择历史版本
    selectVersion(versionId) {
      this.selectedVersionId = versionId
    },
  },
})
```

`frontend/src/store/notification.js`：

```javascript
import { defineStore } from 'pinia'
import client from '../api/client'

// 通知状态：列表、未读数与分页
export const useNotificationStore = defineStore('notification', {
  state: () => ({
    items: [],
    unread: 0,
    total: 0,
    page: 1,
    pageSize: 20,
  }),
  actions: {
    // 加载通知列表
    async load(unreadOnly = false) {
      const response = await client.get('/notifications', {
        params: {
          page: this.page,
          page_size: this.pageSize,
          unread: unreadOnly ? 'true' : 'false',
        },
      })
      this.items = response.data.notifications
      this.unread = response.data.unread
      this.total = response.data.total
    },
    // 标记单条已读
    async markRead(id) {
      await client.post(`/notifications/${id}/read`)
      await this.load()
    },
    // 全部已读
    async markAllRead() {
      await client.post('/notifications/read-all')
      await this.load()
    },
  },
})
```

- [ ] **Step 2: 实现文档页**

`frontend/src/views/DocumentView.vue`：

```vue
<template>
  <div class="space-y-4">
    <div class="flex items-start justify-between gap-4">
      <div>
        <h1 class="text-xl font-semibold">{{ store.document?.title }}</h1>
        <p class="mt-1 text-sm text-slate-500">{{ store.document?.description }}</p>
        <p v-if="store.document?.extract_status === 'failed'"
           class="mt-1 text-xs text-warning-600">
          正文索引失败，全文搜索可能搜不到该文档内容
        </p>
      </div>
      <div class="flex flex-wrap gap-2">
        <a class="btn-secondary" :href="downloadUrl" target="_blank">下载并编辑</a>
        <button v-if="canEdit && !store.document?.is_pdf" class="btn-secondary" @click="uploadVersion">
          上传新版本
        </button>
        <button v-if="canEdit" class="btn-secondary" @click="rename">重命名</button>
        <button v-if="canManage" class="btn-danger" @click="remove">删除</button>
      </div>
    </div>

    <div class="grid grid-cols-1 gap-4 lg:grid-cols-[1fr_280px]">
      <div class="rounded-lg border border-slate-200 bg-white p-4">
        <div class="mb-3 flex items-center justify-between">
          <span class="text-sm font-medium text-slate-700">预览</span>
          <span class="text-xs text-slate-400">{{ currentVersion?.filename }}</span>
        </div>
        <div v-if="store.loading" class="py-10 text-center text-sm text-slate-400">加载中…</div>
        <template v-else>
          <textarea
            v-if="store.document?.can_edit_text"
            v-model="store.content"
            class="h-[60vh] w-full rounded border border-slate-200 p-3 font-mono text-sm"
          ></textarea>
          <div v-else-if="isImage" class="flex justify-center">
            <img :src="previewUrl" class="max-h-[60vh] rounded" alt="预览" />
          </div>
          <iframe
            v-else-if="isPdf || isDocx"
            :src="previewUrl"
            class="h-[60vh] w-full rounded border border-slate-200"
          ></iframe>
          <EmptyState v-else text="该类型不支持在线预览，请下载查看">
            <a class="btn-secondary mt-3" :href="downloadUrl" target="_blank">下载文件</a>
          </EmptyState>
        </template>
        <div v-if="store.document?.can_edit_text" class="mt-3 text-right">
          <button class="btn-primary" @click="saveContent">保存并生成新版本</button>
        </div>
      </div>

      <div class="rounded-lg border border-slate-200 bg-white p-4">
        <h3 class="text-sm font-medium text-slate-700">历史版本</h3>
        <div class="mt-2 space-y-2">
          <div
            v-for="version in store.document?.versions || []"
            :key="version.id"
            class="rounded border px-2 py-2 text-xs"
            :class="version.id === store.selectedVersionId ? 'border-primary-300 bg-primary-50' : 'border-slate-200'"
          >
            <button class="block w-full text-left" @click="store.selectVersion(version.id)">
              v{{ version.version_no }} · {{ version.created_at?.slice(0, 16) }}
            </button>
            <div class="mt-1 flex gap-2 text-primary-600">
              <a :href="versionDownloadUrl(version.id)" target="_blank">下载</a>
              <button v-if="canManage && version.id !== store.document?.current_version?.id"
                      @click="rollback(version)">
                回滚
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { documentsApi } from '../api/documents'
import { errorMessage } from '../api/client'
import { useDocumentStore } from '../store/document'
import { useTreeStore } from '../store/tree'
import EmptyState from '../components/EmptyState.vue'

// 文档页：预览、版本、回滚与内置编辑
const props = defineProps({ documentId: { type: String, required: true } })
const route = useRoute()
const router = useRouter()
const store = useDocumentStore()
const treeStore = useTreeStore()

const currentVersion = computed(() =>
  store.document?.versions?.find((item) => item.id === store.selectedVersionId)
  || store.document?.current_version
)
const canEdit = computed(() =>
  ['edit', 'manage'].includes(store.document?.permission)
)
const canManage = computed(() => store.document?.permission === 'manage')
const isPdf = computed(() => currentVersion.value?.filename?.toLowerCase().endsWith('.pdf'))
const isDocx = computed(() => currentVersion.value?.filename?.toLowerCase().endsWith('.docx'))
const isImage = computed(() =>
  /\.(jpe?g|png)$/i.test(currentVersion.value?.filename || '')
)
const previewUrl = computed(() =>
  documentsApi.previewUrl(props.documentId, currentVersion.value?.id)
)
const downloadUrl = computed(() =>
  documentsApi.downloadUrl(props.documentId, currentVersion.value?.id)
)

// 加载文档
async function load() {
  try {
    await store.load(props.documentId)
  } catch (error) {
    window.alert(errorMessage(error, '加载文档失败'))
  }
}

// 指定版本下载地址
function versionDownloadUrl(versionId) {
  return documentsApi.downloadUrl(props.documentId, versionId)
}

// 上传新版本
function uploadVersion() {
  const input = document.createElement('input')
  input.type = 'file'
  input.onchange = async () => {
    const file = input.files?.[0]
    if (!file) return
    try {
      await documentsApi.uploadVersion(props.documentId, file)
      await Promise.all([load(), treeStore.refresh()])
    } catch (error) {
      window.alert(errorMessage(error, '上传失败'))
    }
  }
  input.click()
}

// 内置编辑保存
async function saveContent() {
  try {
    await documentsApi.saveContent(props.documentId, store.content)
    await load()
    window.alert('已保存为新版本')
  } catch (error) {
    window.alert(errorMessage(error, '保存失败'))
  }
}

// 回滚到指定版本
async function rollback(version) {
  if (!window.confirm(`回滚到 v${version.version_no}？将生成新版本。`)) return
  try {
    await documentsApi.rollback(props.documentId, version.id)
    await load()
  } catch (error) {
    window.alert(errorMessage(error, '回滚失败'))
  }
}

// 重命名
async function rename() {
  const title = window.prompt('新标题：', store.document.title)
  if (!title || title === store.document.title) return
  try {
    await documentsApi.update(props.documentId, { title })
    await Promise.all([load(), treeStore.refresh()])
  } catch (error) {
    window.alert(errorMessage(error))
  }
}

// 删除文档
async function remove() {
  if (!window.confirm('删除后进入回收站，确定继续？')) return
  try {
    await documentsApi.remove(props.documentId)
    await treeStore.refresh()
    router.push('/')
  } catch (error) {
    window.alert(errorMessage(error))
  }
}

watch(() => route.params.documentId, load)
onMounted(load)
</script>

<style scoped>
.btn-primary {
  padding: 6px 14px;
  border-radius: 6px;
  background: #2563eb;
  color: #fff;
  font-size: 13px;
}
.btn-secondary {
  padding: 6px 14px;
  border-radius: 6px;
  border: 1px solid #e2e8f0;
  font-size: 13px;
}
.btn-danger {
  padding: 6px 14px;
  border-radius: 6px;
  background: #dc2626;
  color: #fff;
  font-size: 13px;
}
</style>
```

- [ ] **Step 3: 实现搜索页**

`frontend/src/views/SearchView.vue`：

```vue
<template>
  <div class="space-y-5">
    <div class="flex items-center gap-2">
      <input v-model="keyword" class="input flex-1" placeholder="输入关键词" @keyup.enter="search" />
      <button class="btn-primary" @click="search">搜索</button>
    </div>

    <div v-if="loading" class="py-10 text-center text-sm text-slate-400">搜索中…</div>
    <template v-else>
      <section v-for="group in groups" :key="group.key" class="space-y-2">
        <h2 class="text-sm font-semibold text-slate-600">
          {{ group.label }}（{{ group.items.length }}）
        </h2>
        <EmptyState v-if="!group.items.length" :text="`没有匹配的${group.label}`" />
        <div v-else class="divide-y divide-slate-100 rounded-lg border border-slate-200 bg-white">
          <button
            v-for="item in group.items"
            :key="`${group.key}-${item.id}`"
            class="block w-full px-4 py-3 text-left hover:bg-slate-50"
            @click="open(item)"
          >
            <div class="flex items-center gap-2">
              <span class="text-sm text-slate-800">{{ item.title }}</span>
              <PermissionBadge :permission="item.permission" />
            </div>
            <p class="mt-1 text-xs text-slate-500" v-html="highlight(item.snippet)"></p>
          </button>
        </div>
      </section>
    </template>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { searchApi } from '../api/search'
import { errorMessage } from '../api/client'
import PermissionBadge from '../components/PermissionBadge.vue'
import EmptyState from '../components/EmptyState.vue'

// 搜索页：分组展示分类、表、文档结果并高亮关键词
const route = useRoute()
const router = useRouter()
const keyword = ref(route.query.q || '')
const result = ref({ categories: [], tables: [], documents: [] })
const loading = ref(false)

const groups = computed(() => [
  { key: 'categories', label: '分类', items: result.value.categories },
  { key: 'tables', label: '资料表', items: result.value.tables },
  { key: 'documents', label: '文档', items: result.value.documents },
])

// 执行搜索
async function search() {
  if (!keyword.value.trim()) return
  loading.value = true
  try {
    const response = await searchApi.query(keyword.value.trim())
    result.value = response.data
  } catch (error) {
    window.alert(errorMessage(error, '搜索失败'))
  } finally {
    loading.value = false
  }
}

// 关键词高亮，先转义再替换，避免 XSS
function highlight(text) {
  const safe = (text || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
  if (!keyword.value) return safe
  const escaped = keyword.value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
  return safe.replace(
    new RegExp(escaped, 'gi'),
    (match) => `<mark class="bg-warning-200">${match}</mark>`
  )
}

// 打开搜索结果
function open(item) {
  if (item.node_type === 'category') {
    router.push({ name: 'category', params: { nodeId: item.id } })
  } else if (item.node_type === 'table') {
    router.push({ name: 'table', params: { tableId: item.id } })
  } else {
    router.push({ name: 'document', params: { documentId: item.id } })
  }
}

watch(() => route.query.q, (value) => {
  keyword.value = value || ''
  if (keyword.value) search()
})
onMounted(() => { if (keyword.value) search() })
</script>

<style scoped>
.input {
  border: 1px solid #e2e8f0;
  border-radius: 6px;
  padding: 8px 12px;
  font-size: 14px;
  outline: none;
}
.btn-primary {
  padding: 8px 18px;
  border-radius: 6px;
  background: #2563eb;
  color: #fff;
  font-size: 14px;
}
</style>
```

- [ ] **Step 4: 实现通知页并接上铃铛**

`frontend/src/views/NotificationsView.vue`：

```vue
<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between">
      <h1 class="text-xl font-semibold">通知</h1>
      <button class="text-sm text-primary-600" @click="store.markAllRead()">全部已读</button>
    </div>
    <EmptyState v-if="!store.items.length" text="暂无通知" />
    <div v-else class="divide-y divide-slate-100 rounded-lg border border-slate-200 bg-white">
      <button
        v-for="item in store.items"
        :key="item.id"
        class="block w-full px-4 py-3 text-left hover:bg-slate-50"
        :class="{ 'bg-primary-50/40': !item.is_read }"
        @click="open(item)"
      >
        <div class="flex items-center gap-2">
          <span class="text-sm text-slate-800">{{ item.title }}</span>
          <span v-if="!item.is_read" class="h-2 w-2 rounded-full bg-danger-500"></span>
        </div>
        <p class="mt-1 text-xs text-slate-500">{{ item.content }}</p>
        <p class="mt-1 text-[11px] text-slate-400">{{ item.created_at?.slice(0, 16) }}</p>
      </button>
    </div>
  </div>
</template>

<script setup>
import { onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useNotificationStore } from '../store/notification'
import EmptyState from '../components/EmptyState.vue'

// 通知页：展示通知并支持跳转
const store = useNotificationStore()
const router = useRouter()

// 打开通知链接并标记已读
async function open(item) {
  if (!item.is_read) await store.markRead(item.id)
  if (item.link) router.push(item.link)
}

onMounted(() => store.load())
</script>
```

`frontend/src/components/NotificationBell.vue` 替换为：

```vue
<template>
  <router-link to="/notifications" class="relative text-slate-500 hover:text-primary-700">
    <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
        d="M15 17h5l-1.4-1.4A2 2 0 0118 14.2V11a6 6 0 10-12 0v3.2a2 2 0 01-.6 1.4L4 17h5m6 0a3 3 0 11-6 0" />
    </svg>
    <span
      v-if="store.unread > 0"
      class="absolute -top-1 -right-1 min-w-4 h-4 rounded-full bg-danger-500 text-white text-[10px] leading-4 text-center px-1"
    >
      {{ store.unread > 99 ? '99+' : store.unread }}
    </span>
  </router-link>
</template>

<script setup>
import { onMounted } from 'vue'
import { useNotificationStore } from '../store/notification'

// 通知铃铛：显示未读数并跳转通知页
const store = useNotificationStore()
onMounted(() => store.load())
</script>
```

在 `frontend/src/router/index.js` 的 `AppLayout` children 中增加：

```javascript
      {
        path: 'notifications',
        name: 'notifications',
        component: () => import('../views/NotificationsView.vue'),
      },
```

- [ ] **Step 5: 编译验证**

```powershell
npm run build
```

预期：仍缺少 `RecycleBinView.vue` 等视图，记录为预期失败。

---

### Task 6: 管理页（用户、组、审计、回收站、授权面板）

**Files:**
- Create: `frontend/src/components/AclPanel.vue`
- Create: `frontend/src/views/AdminUsersView.vue`
- Create: `frontend/src/views/AdminGroupsView.vue`
- Create: `frontend/src/views/AuditLogView.vue`
- Create: `frontend/src/views/RecycleBinView.vue`
- Modify: `frontend/src/views/CategoryView.vue`（挂授权面板入口）

**Interfaces:**
- Consumes: `adminApi`、`nodesApi.aclPanel`、`nodesApi.grantAcl`、`nodesApi.revokeAcl`、`nodesApi.explain`
- Produces: 用户审核/停用/重置密码、组管理、审计筛选、回收站恢复/彻底删除、授权面板

- [ ] **Step 1: 实现授权面板**

`frontend/src/components/AclPanel.vue`：

```vue
<template>
  <div class="fixed inset-0 z-40 flex items-center justify-center bg-black/30">
    <div class="w-[560px] max-h-[80vh] overflow-y-auto rounded-lg bg-white p-5 shadow-xl">
      <div class="flex items-center justify-between">
        <h3 class="text-base font-semibold">授权 · {{ panel?.node_name }}</h3>
        <button class="text-slate-400" @click="$emit('close')">✕</button>
      </div>

      <div class="mt-3 rounded bg-slate-50 px-3 py-2 text-xs text-slate-600">
        当前有效权限：{{ panel?.permission }}，可授范围：{{ panel?.grantable?.join(' / ') }}
      </div>

      <h4 class="mt-4 text-sm font-medium text-slate-700">直接授权</h4>
      <div class="mt-2 space-y-2">
        <div
          v-for="item in panel?.direct || []"
          :key="item.id"
          class="flex items-center gap-2 rounded border border-slate-200 px-3 py-2 text-sm"
        >
          <span class="flex-1">
            {{ item.principal_name }}
            <span class="text-xs text-slate-400">
              （{{ item.principal_type === 'group' ? '组' : '用户' }}）
            </span>
          </span>
          <select v-model="item.permission" class="input w-24" @change="updateGrant(item)">
            <option v-for="level in panel.grantable" :key="level" :value="level">
              {{ level }}
            </option>
          </select>
          <button class="text-xs text-danger-600" @click="revoke(item)">撤销</button>
        </div>
        <p v-if="!panel?.direct?.length" class="text-xs text-slate-400">暂无直接授权</p>
      </div>

      <h4 class="mt-4 text-sm font-medium text-slate-700">继承授权</h4>
      <div class="mt-2 space-y-2">
        <div
          v-for="item in panel?.inherited || []"
          :key="item.node_id"
          class="rounded border border-slate-100 bg-slate-50 px-3 py-2 text-xs text-slate-600"
        >
          来自「{{ item.node_name }}」：{{ item.permission }}
          <span v-for="entry in item.entries" :key="`${entry.principal_type}-${entry.principal_id}`">
            · {{ entry.principal_name }}（{{ entry.permission }}）
          </span>
        </div>
        <p v-if="!panel?.inherited?.length" class="text-xs text-slate-400">无继承授权</p>
      </div>

      <h4 class="mt-4 text-sm font-medium text-slate-700">新增授权</h4>
      <div class="mt-2 flex flex-wrap gap-2">
        <select v-model="draft.principal_type" class="input w-24">
          <option value="user">用户</option>
          <option value="group">用户组</option>
        </select>
        <select v-model="draft.principal_id" class="input flex-1">
          <option :value="null">选择对象</option>
          <option v-for="item in principals" :key="item.id" :value="item.id">
            {{ item.name }}
          </option>
        </select>
        <select v-model="draft.permission" class="input w-24">
          <option v-for="level in panel?.grantable || []" :key="level" :value="level">
            {{ level }}
          </option>
        </select>
        <button class="btn-primary" @click="grant">授权</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { nodesApi } from '../api/nodes'
import { adminApi } from '../api/admin'
import { errorMessage } from '../api/client'

// 授权面板：直接授权、继承说明与新增授权
const props = defineProps({ nodeId: { type: [String, Number], required: true } })
const emit = defineEmits(['close', 'changed'])
const panel = ref(null)
const users = ref([])
const groups = ref([])
const draft = reactive({ principal_type: 'user', principal_id: null, permission: 'view' })

const principals = computed(() =>
  draft.principal_type === 'user'
    ? users.value.map((item) => ({ id: item.id, name: item.username }))
    : groups.value.map((item) => ({ id: item.id, name: item.name }))
)

// 加载面板与可选主体
async function load() {
  try {
    const response = await nodesApi.aclPanel(props.nodeId)
    panel.value = response.data.panel
    const [userResponse, groupResponse] = await Promise.all([
      adminApi.users(),
      adminApi.groups(),
    ])
    users.value = userResponse.data.users
    groups.value = groupResponse.data.groups
  } catch (error) {
    window.alert(errorMessage(error, '加载授权面板失败'))
  }
}

// 新增或更新授权
async function grant() {
  if (!draft.principal_id) {
    window.alert('请选择授权对象')
    return
  }
  try {
    await nodesApi.grantAcl(props.nodeId, { ...draft })
    await load()
    emit('changed')
  } catch (error) {
    window.alert(errorMessage(error, '授权失败'))
  }
}

// 修改已有授权档位
async function updateGrant(item) {
  try {
    await nodesApi.grantAcl(props.nodeId, {
      principal_type: item.principal_type,
      principal_id: item.principal_id,
      permission: item.permission,
    })
    emit('changed')
  } catch (error) {
    window.alert(errorMessage(error, '修改授权失败'))
    await load()
  }
}

// 撤销授权
async function revoke(item) {
  if (!window.confirm('撤销该授权？')) return
  try {
    await nodesApi.revokeAcl(props.nodeId, {
      principal_type: item.principal_type,
      principal_id: item.principal_id,
    })
    await load()
    emit('changed')
  } catch (error) {
    window.alert(errorMessage(error, '撤销失败'))
  }
}

onMounted(load)
</script>

<style scoped>
.input {
  border: 1px solid #e2e8f0;
  border-radius: 6px;
  padding: 6px 10px;
  font-size: 13px;
  outline: none;
}
.btn-primary {
  padding: 6px 14px;
  border-radius: 6px;
  background: #2563eb;
  color: #fff;
  font-size: 13px;
}
</style>
```

- [ ] **Step 2: 在分类页挂授权入口**

在 `CategoryView.vue` 的操作区增加按钮：

```vue
        <button v-if="canManage" class="btn-secondary" @click="aclVisible = true">
          授权
        </button>
```

并在模板末尾加入：

```vue
    <AclPanel
      v-if="aclVisible"
      :node-id="node.id"
      @close="aclVisible = false"
      @changed="load"
    />
```

脚本中补充：

```javascript
import AclPanel from '../components/AclPanel.vue'

const aclVisible = ref(false)
```

- [ ] **Step 3: 实现用户管理页**

`frontend/src/views/AdminUsersView.vue`：

```vue
<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between">
      <h1 class="text-xl font-semibold">用户管理</h1>
      <button class="btn-primary" @click="createUser">新建用户</button>
    </div>

    <div class="overflow-x-auto rounded-lg border border-slate-200 bg-white">
      <table class="min-w-full text-sm">
        <thead class="bg-slate-50 text-slate-500">
          <tr>
            <th class="px-3 py-2 text-left">用户名</th>
            <th class="px-3 py-2 text-left">邮箱</th>
            <th class="px-3 py-2 text-left">角色</th>
            <th class="px-3 py-2 text-left">状态</th>
            <th class="px-3 py-2 text-right">操作</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-slate-100">
          <tr v-for="user in users" :key="user.id">
            <td class="px-3 py-2">{{ user.username }}</td>
            <td class="px-3 py-2 text-slate-500">{{ user.email || '-' }}</td>
            <td class="px-3 py-2">{{ user.role === 'admin' ? '管理员' : '普通用户' }}</td>
            <td class="px-3 py-2">{{ statusLabel(user.status) }}</td>
            <td class="px-3 py-2 text-right">
              <button v-if="user.status === 'pending'" class="text-xs text-success-600"
                      @click="setStatus(user, 'active')">通过</button>
              <button v-if="user.status === 'active'" class="ml-2 text-xs text-warning-600"
                      @click="setStatus(user, 'disabled')">停用</button>
              <button v-if="user.status === 'disabled'" class="ml-2 text-xs text-success-600"
                      @click="setStatus(user, 'active')">启用</button>
              <button class="ml-2 text-xs text-primary-600" @click="resetPassword(user)">重置密码</button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { adminApi } from '../api/admin'
import { errorMessage } from '../api/client'

// 用户管理：审核、停用/启用、重置密码
const users = ref([])

// 状态中文
function statusLabel(status) {
  return { pending: '待审核', active: '正常', disabled: '已停用' }[status] || status
}

// 加载用户
async function load() {
  try {
    const response = await adminApi.users()
    users.value = response.data.users
  } catch (error) {
    window.alert(errorMessage(error, '加载用户失败'))
  }
}

// 设置账号状态
async function setStatus(user, status) {
  try {
    await adminApi.updateUser(user.id, { status })
    await load()
  } catch (error) {
    window.alert(errorMessage(error))
  }
}

// 重置密码并展示临时密码
async function resetPassword(user) {
  if (!window.confirm(`重置 ${user.username} 的密码？`)) return
  try {
    const response = await adminApi.updateUser(user.id, { reset_password: true })
    window.alert(`临时密码：${response.data.temporary_password}\n请转告用户首次登录后修改。`)
    await load()
  } catch (error) {
    window.alert(errorMessage(error))
  }
}

// 新建用户
async function createUser() {
  const username = window.prompt('用户名：')
  if (!username) return
  const password = window.prompt('初始密码（至少 8 位，含字母与数字）：')
  if (!password) return
  try {
    await adminApi.createUser({ username, password })
    await load()
  } catch (error) {
    window.alert(errorMessage(error, '创建失败'))
  }
}

onMounted(load)
</script>

<style scoped>
.btn-primary {
  padding: 6px 14px;
  border-radius: 6px;
  background: #2563eb;
  color: #fff;
  font-size: 13px;
}
</style>
```

- [ ] **Step 4: 实现用户组页**

`frontend/src/views/AdminGroupsView.vue`：

```vue
<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between">
      <h1 class="text-xl font-semibold">用户组</h1>
      <button class="btn-primary" @click="createGroup">新建用户组</button>
    </div>

    <EmptyState v-if="!groups.length" text="还没有用户组" />
    <div v-else class="space-y-3">
      <div v-for="group in groups" :key="group.id"
           class="rounded-lg border border-slate-200 bg-white p-4">
        <div class="flex items-center justify-between">
          <div>
            <h3 class="text-sm font-medium text-slate-800">{{ group.name }}</h3>
            <p class="text-xs text-slate-500">{{ group.description || '无说明' }} · {{ group.member_count }} 人</p>
          </div>
          <div class="flex gap-2">
            <button class="text-xs text-primary-600" @click="editMembers(group)">管理成员</button>
            <button class="text-xs text-danger-600" @click="removeGroup(group)">删除</button>
          </div>
        </div>
        <div class="mt-2 flex flex-wrap gap-1">
          <span v-for="memberId in group.member_ids" :key="memberId"
                class="rounded bg-slate-100 px-2 py-0.5 text-xs text-slate-600">
            {{ usernameOf(memberId) }}
          </span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { adminApi } from '../api/admin'
import { errorMessage } from '../api/client'
import EmptyState from '../components/EmptyState.vue'

// 用户组管理：建组、管理成员、删除
const groups = ref([])
const users = ref([])

// 用户名映射
function usernameOf(userId) {
  return users.value.find((item) => item.id === userId)?.username || userId
}

// 加载组与用户
async function load() {
  try {
    const [groupResponse, userResponse] = await Promise.all([
      adminApi.groups(),
      adminApi.users(),
    ])
    groups.value = groupResponse.data.groups
    users.value = userResponse.data.users
  } catch (error) {
    window.alert(errorMessage(error, '加载用户组失败'))
  }
}

// 新建组
async function createGroup() {
  const name = window.prompt('用户组名称：')
  if (!name) return
  const description = window.prompt('说明（可空）：') || ''
  try {
    await adminApi.createGroup({ name, description })
    await load()
  } catch (error) {
    window.alert(errorMessage(error, '创建失败'))
  }
}

// 管理成员：输入逗号分隔的用户名
async function editMembers(group) {
  const current = group.member_ids.map(usernameOf).join(',')
  const input = window.prompt('输入成员用户名，逗号分隔：', current)
  if (input === null) return
  const ids = input
    .split(',')
    .map((name) => name.trim())
    .filter(Boolean)
    .map((name) => users.value.find((item) => item.username === name)?.id)
    .filter(Boolean)
  try {
    await adminApi.updateGroup(group.id, { member_ids: ids })
    await load()
  } catch (error) {
    window.alert(errorMessage(error, '保存成员失败'))
  }
}

// 删除组
async function removeGroup(group) {
  if (!window.confirm(`删除用户组“${group.name}”？`)) return
  try {
    await adminApi.removeGroup(group.id)
    await load()
  } catch (error) {
    window.alert(errorMessage(error))
  }
}

onMounted(load)
</script>

<style scoped>
.btn-primary {
  padding: 6px 14px;
  border-radius: 6px;
  background: #2563eb;
  color: #fff;
  font-size: 13px;
}
</style>
```

- [ ] **Step 5: 实现审计与回收站页**

`frontend/src/views/AuditLogView.vue`：

```vue
<template>
  <div class="space-y-4">
    <h1 class="text-xl font-semibold">审计日志</h1>
    <div class="flex flex-wrap gap-2">
      <input v-model="filters.action" class="input w-44" placeholder="动作，如 node.create" />
      <input v-model="filters.target_type" class="input w-32" placeholder="对象类型" />
      <input v-model="filters.start" type="date" class="input" />
      <input v-model="filters.end" type="date" class="input" />
      <button class="btn-primary" @click="load">查询</button>
    </div>

    <div class="overflow-x-auto rounded-lg border border-slate-200 bg-white">
      <table class="min-w-full text-sm">
        <thead class="bg-slate-50 text-slate-500">
          <tr>
            <th class="px-3 py-2 text-left">时间</th>
            <th class="px-3 py-2 text-left">操作人</th>
            <th class="px-3 py-2 text-left">动作</th>
            <th class="px-3 py-2 text-left">对象</th>
            <th class="px-3 py-2 text-left">IP</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-slate-100">
          <tr v-for="item in items" :key="item.id">
            <td class="px-3 py-2 text-slate-500">{{ item.created_at?.replace('T', ' ').slice(0, 19) }}</td>
            <td class="px-3 py-2">{{ item.username || '-' }}</td>
            <td class="px-3 py-2">{{ item.action }}</td>
            <td class="px-3 py-2">{{ item.target_type }} · {{ item.target_name }}</td>
            <td class="px-3 py-2 text-slate-500">{{ item.ip || '-' }}</td>
          </tr>
        </tbody>
      </table>
    </div>

    <div class="flex justify-end gap-2 text-sm">
      <button class="btn-secondary" :disabled="page <= 1" @click="page -= 1; load()">上一页</button>
      <span class="text-slate-500">第 {{ page }} 页，共 {{ total }} 条</span>
      <button class="btn-secondary" :disabled="page * pageSize >= total" @click="page += 1; load()">下一页</button>
    </div>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { adminApi } from '../api/admin'
import { errorMessage } from '../api/client'

// 审计日志：筛选与分页
const filters = reactive({ action: '', target_type: '', start: '', end: '' })
const items = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = 20

// 加载审计
async function load() {
  try {
    const params = { page: page.value, page_size: pageSize }
    Object.entries(filters).forEach(([key, value]) => {
      if (value) params[key] = value
    })
    const response = await adminApi.auditLogs(params)
    items.value = response.data.items
    total.value = response.data.total
  } catch (error) {
    window.alert(errorMessage(error, '加载审计失败'))
  }
}

onMounted(load)
</script>

<style scoped>
.input {
  border: 1px solid #e2e8f0;
  border-radius: 6px;
  padding: 6px 10px;
  font-size: 13px;
}
.btn-primary {
  padding: 6px 14px;
  border-radius: 6px;
  background: #2563eb;
  color: #fff;
  font-size: 13px;
}
.btn-secondary {
  padding: 6px 14px;
  border-radius: 6px;
  border: 1px solid #e2e8f0;
  font-size: 13px;
}
</style>
```

`frontend/src/views/RecycleBinView.vue`：

```vue
<template>
  <div class="space-y-4">
    <h1 class="text-xl font-semibold">回收站</h1>
    <EmptyState v-if="!batches.length" text="回收站为空" />
    <div v-else class="divide-y divide-slate-100 rounded-lg border border-slate-200 bg-white">
      <div v-for="batch in batches" :key="batch.batch_id"
           class="flex items-center gap-3 px-4 py-3">
        <div class="flex-1">
          <p class="text-sm text-slate-800">{{ batch.root_name }}</p>
          <p class="text-xs text-slate-400">
            {{ batch.node_count }} 个节点 · 删除于 {{ batch.deleted_at?.replace('T', ' ').slice(0, 16) }}
          </p>
        </div>
        <button class="text-xs text-primary-600" @click="restore(batch)">恢复</button>
        <button class="text-xs text-danger-600" @click="purge(batch)">彻底删除</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { adminApi } from '../api/admin'
import { errorMessage } from '../api/client'
import { useTreeStore } from '../store/tree'
import EmptyState from '../components/EmptyState.vue'

// 回收站：整批恢复与彻底删除
const batches = ref([])
const treeStore = useTreeStore()

// 加载批次
async function load() {
  try {
    const response = await adminApi.recycleBin({ page: 1, page_size: 50 })
    batches.value = response.data.batches
  } catch (error) {
    window.alert(errorMessage(error, '加载回收站失败'))
  }
}

// 整批恢复
async function restore(batch) {
  if (!window.confirm(`恢复“${batch.root_name}”及其全部子节点？`)) return
  try {
    await adminApi.restore(batch.batch_id)
    await Promise.all([load(), treeStore.refresh()])
  } catch (error) {
    window.alert(errorMessage(error, '恢复失败'))
  }
}

// 彻底删除：输入名称二次确认
async function purge(batch) {
  const name = window.prompt(
    `彻底删除不可恢复，请输入“${batch.root_name}”确认：`
  )
  if (name === null) return
  try {
    await adminApi.purge(batch.batch_id, name)
    await load()
  } catch (error) {
    window.alert(errorMessage(error, '删除失败'))
  }
}

onMounted(load)
</script>
```

- [ ] **Step 6: 编译验证**

```powershell
npm run build
```

预期：编译通过，输出 `dist`。若报 `AppLayout` 路径错误，检查 `layouts/AppLayout.vue` 是否已创建。

---

## 自查：规格覆盖与验收清单

### 已覆盖的规格条目

| 规格条目 | 对应任务 |
| --- | --- |
| 14.1 主框架 AppLayout / TopBar / SideTree / ContentPane | Task 2 |
| 14.2 登录注册、主框架、分类页、表数据页、表设计页、文档页、授权面板、用户管理、审计、回收站 | Task 1 至 Task 6 |
| 3.2 分类页混排 + 只看表/只看文档 | Task 3 |
| 4.3 保密节点不可见（依赖后端过滤） | Task 2 |
| 4.4 受限节点申请入口 | Task 2 |
| 5.4 字段设计器加字段/软删字段 | Task 4 |
| 5.6 5 万行提示 | Task 4 |
| 5.7 导入错误提示与重复确认 | Task 4 |
| 5.8 导出与含附件导出 | Task 4 |
| 6.2 下载并编辑、上传新版本、txt/md 内置编辑 | Task 5 |
| 6.3 版本列表、下载、回滚 | Task 5 |
| 6.4 PDF 不展示上传新版本入口 | Task 5 |
| 6.5 预览（pdf iframe、docx iframe、图片、文本） | Task 5 |
| 7.2 搜索结果分组与高亮 | Task 5 |
| 8.3 通知铃铛与通知页 | Task 5 |
| 10 冲突弹窗覆盖/重新加载、离开提示 | Task 3、Task 4 |

### 人工验收清单（对应规格 16.3）

1. 管理员建三级分类，在叶子建表、传文档。
2. 授予普通用户某分类 `view`，该用户只能看到该分类及子内容。
3. 子分类额外授 `edit`，用户可在该子分类加行，但父分类不可。
4. 保密节点对无权限用户不可见、不可搜、不可申请。
5. 上传 600 行 Excel，第 301 行日期非法 → 整批不导入，报告可下载。
6. 导出含附件 → zip 内 Excel 与按行分目录的附件齐全。
7. 两人同时编辑同一行 → 后保存者收到 409 冲突提示。
8. 删除含 3 层子节点的分类 → 回收站可见，整批恢复成功。
9. docx / pdf 预览正常，txt 可在网页内编辑并生成新版本。
10. 全局搜索能命中文档正文中的关键词。

### 本计划采用的实现口径（需评审确认）

1. **树加载方式**：一次拉取整棵可见树，不做懒加载；50 人规模下节点量可控，交互更简单。
2. **受限节点交互**：点击受限节点直接弹申请理由，不进入详情页，避免暴露子结构。
3. **文档预览**：docx 用 iframe 直接加载原文件，由浏览器下载行为兜底；`mammoth` 转 HTML 作为二期优化项。
4. **离开提示**：行编辑抽屉内未保存时关闭需确认；跨路由离开的全局 `beforeunload` 在第六阶段补。
5. **附件上传时机**：必须先保存行拿到 `row_id` 再上传附件，与规格 10 一致。
6. **审计页时间筛选**：传 `YYYY-MM-DD`，后端按当天 00:00:00 解析，结束日期不自动加一天（如需含当天，第六阶段补）。

### 类型与命名一致性检查

- 路由参数统一 `nodeId`、`tableId`、`documentId`，与后端主键含义一致。
- 所有接口调用集中在 `src/api/`，组件不直接写 URL。
- 权限判断统一读 `permission` 字段，不根据角色猜测。
- 通知未读数统一由 `/api/notifications` 返回，前端不自行累加。
