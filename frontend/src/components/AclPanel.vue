<template>
  <div data-test="acl-panel" class="fixed inset-0 z-40 flex items-center justify-center bg-black/30">
    <div class="w-[560px] max-h-[80vh] overflow-y-auto rounded-lg bg-white p-5 shadow-xl">
      <div class="flex items-center justify-between">
        <h3 class="text-base font-semibold">授权 · {{ panel?.node_name }}</h3>
        <button class="text-slate-400" @click="$emit('close')">✕</button>
      </div>

      <div class="mt-3 rounded bg-slate-50 px-3 py-2 text-xs text-slate-600">
        当前有效权限：{{ permissionLabel(panel?.permission) }}，可授范围：{{
          panel?.grantable?.map(permissionLabel).join(' / ')
        }}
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
              {{ permissionLabel(level) }}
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
          来自「{{ item.node_name }}」：{{ permissionLabel(item.permission) }}
          <span v-for="entry in item.entries" :key="`${entry.principal_type}-${entry.principal_id}`">
            · {{ entry.principal_name }}（{{ permissionLabel(entry.permission) }}）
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
        <input
          v-model="keyword"
          class="input flex-1"
          type="search"
          placeholder="搜索用户名"
          aria-label="搜索授权对象"
        />
        <select v-model="draft.principal_id" class="input flex-1">
          <option :value="null">选择对象</option>
          <option v-for="item in principals" :key="item.id" :value="item.id">
            {{ item.name }}
          </option>
        </select>
        <select v-model="draft.permission" class="input w-24">
          <option v-for="level in panel?.grantable || []" :key="level" :value="level">
            {{ permissionLabel(level) }}
          </option>
        </select>
        <button class="btn-primary" @click="grant">授权</button>
      </div>
      <p v-if="!keyword && principalsTotal > principals.length" class="mt-1 text-xs text-slate-400">
        共 {{ principalsTotal }} 个可选对象，继续输入以搜索
      </p>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { nodesApi } from '../api/nodes'
import { errorMessage } from '../api/client'
import { permissionLabel } from '../utils/permission'
import { useUiStore } from '../store/ui'

// 授权面板：直接授权、继承说明与新增授权
const props = defineProps({ nodeId: { type: [String, Number], required: true } })
const emit = defineEmits(['close', 'changed'])
const ui = useUiStore()
const panel = ref(null)
const users = ref([])
const groups = ref([])
const keyword = ref('')
const principalsTotal = ref(0)
const draft = reactive({ principal_type: 'user', principal_id: null, permission: 'view' })

const principals = computed(() =>
  draft.principal_type === 'user'
    ? users.value.map((item) => ({ id: item.id, name: item.name }))
    : groups.value.map((item) => ({ id: item.id, name: item.name }))
)

// 加载可选主体：只取 active 且排除自己，默认前 20 条，输入关键词后远程搜索
async function loadPrincipals() {
  const params = { page: 1, page_size: 20 }
  if (keyword.value.trim()) params.q = keyword.value.trim()
  const response = await nodesApi.aclPrincipals(props.nodeId, params)
  users.value = response.data.users
  groups.value = response.data.groups
  principalsTotal.value = response.data.total ?? response.data.users.length
}

// 加载面板与可选主体
async function load() {
  try {
    const response = await nodesApi.aclPanel(props.nodeId)
    panel.value = response.data.panel
    await loadPrincipals()
  } catch (error) {
    ui.toast(errorMessage(error, '加载授权面板失败'), 'error')
  }
}

// 关键词输入防抖 300ms，避免每敲一个字母就打一次接口
let searchTimer = null
watch(keyword, () => {
  clearTimeout(searchTimer)
  searchTimer = setTimeout(() => {
    draft.principal_id = null
    loadPrincipals().catch((error) => {
      ui.toast(errorMessage(error, '搜索授权对象失败'), 'error')
    })
  }, 300)
})

// 新增或更新授权
async function grant() {
  if (!draft.principal_id) {
    ui.toast('请选择授权对象', 'error')
    return
  }
  try {
    await nodesApi.grantAcl(props.nodeId, { ...draft })
    await load()
    emit('changed')
  } catch (error) {
    ui.toast(errorMessage(error, '授权失败'), 'error')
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
    ui.toast(errorMessage(error, '修改授权失败'), 'error')
    await load()
  }
}

// 撤销授权
async function revoke(item) {
  const confirmed = await ui.confirm({
    title: '撤销授权',
    message: '撤销该授权？',
    confirmText: '撤销',
    danger: true,
  })
  if (!confirmed) return
  try {
    await nodesApi.revokeAcl(props.nodeId, {
      principal_type: item.principal_type,
      principal_id: item.principal_id,
    })
    await load()
    emit('changed')
  } catch (error) {
    ui.toast(errorMessage(error, '撤销失败'), 'error')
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
