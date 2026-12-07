<template>
  <div data-test="acl-panel" class="acl-overlay">
    <div class="acl-panel" role="dialog" aria-modal="true" aria-label="授权">
      <header class="acl-panel__head">
        <h3>授权 · {{ panel?.node_name }}</h3>
        <button type="button" class="acl-panel__close" aria-label="关闭" @click="$emit('close')">
          ✕
        </button>
      </header>

      <p class="acl-summary">
        当前有效权限：{{ permissionLabel(panel?.permission) }}，可授范围：{{
          panel?.grantable?.map(permissionLabel).join(' / ')
        }}
      </p>

      <section class="acl-section">
        <h4>直接授权</h4>
        <div class="acl-list">
          <div
            v-for="item in panel?.direct || []"
            :key="item.id"
            class="acl-row"
          >
            <span class="acl-row__name">
              {{ item.principal_name }}
              <span class="acl-row__type">
                （{{ item.principal_type === 'group' ? '组' : '用户' }}）
              </span>
            </span>
            <select
              v-model="item.permission"
              class="acl-input acl-input--level"
              @change="updateGrant(item)"
            >
              <option v-for="level in panel.grantable" :key="level" :value="level">
                {{ permissionLabel(level) }}
              </option>
            </select>
            <button type="button" class="acl-row__revoke" @click="revoke(item)">撤销</button>
          </div>
          <p v-if="!panel?.direct?.length" class="acl-empty">暂无直接授权</p>
        </div>
      </section>

      <section class="acl-section">
        <h4>继承授权</h4>
        <div class="acl-list">
          <div
            v-for="item in panel?.inherited || []"
            :key="item.node_id"
            class="acl-inherited"
          >
            来自「{{ item.node_name }}」：{{ permissionLabel(item.permission) }}
            <span v-for="entry in item.entries" :key="`${entry.principal_type}-${entry.principal_id}`">
              · {{ entry.principal_name }}（{{ permissionLabel(entry.permission) }}）
            </span>
          </div>
          <p v-if="!panel?.inherited?.length" class="acl-empty">无继承授权</p>
        </div>
      </section>

      <section class="acl-section">
        <h4>新增授权</h4>
        <div class="acl-form">
          <select v-model="draft.principal_type" class="acl-input acl-input--level">
            <option value="user">用户</option>
            <option value="group">用户组</option>
          </select>
          <input
            v-model="keyword"
            class="acl-input acl-input--grow"
            type="search"
            placeholder="搜索用户名"
            aria-label="搜索授权对象"
          />
          <select v-model="draft.principal_id" class="acl-input acl-input--grow">
            <option :value="null">选择对象</option>
            <option v-for="item in principals" :key="item.id" :value="item.id">
              {{ item.name }}
            </option>
          </select>
          <select v-model="draft.permission" class="acl-input acl-input--level">
            <option v-for="level in panel?.grantable || []" :key="level" :value="level">
              {{ permissionLabel(level) }}
            </option>
          </select>
          <button type="button" class="acl-submit" @click="grant">授权</button>
        </div>
        <p v-if="!keyword && principalsTotal > principals.length" class="acl-hint">
          共 {{ principalsTotal }} 个可选对象，继续输入以搜索
        </p>
      </section>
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
.acl-overlay {
  position: fixed;
  inset: 0;
  z-index: 130;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
  background: var(--overlay);
}

.acl-panel {
  width: min(620px, 100%);
  max-height: 82vh;
  overflow-y: auto;
  padding: 24px;
  border: 1px solid var(--rule);
  border-radius: var(--radius-lg);
  background: var(--paper-raised);
  box-shadow: var(--shadow-3);
}

.acl-panel__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.acl-panel__head h3 {
  font-family: var(--font-display);
  font-size: var(--text-lg);
  font-weight: 600;
  letter-spacing: -0.01em;
  color: var(--ink);
}

.acl-panel__close {
  display: grid;
  width: 32px;
  height: 32px;
  place-items: center;
  border-radius: var(--radius-xs);
  color: var(--ink-soft);
}

.acl-panel__close:hover {
  background: var(--paper-sunken);
  color: var(--ink);
}

.acl-summary {
  margin-top: 12px;
  padding: 10px 12px;
  border: 1px solid var(--rule);
  border-radius: var(--radius-sm);
  background: var(--paper-sunken);
  font-size: var(--text-xs);
  line-height: 1.6;
  color: var(--ink-soft);
}

.acl-section {
  margin-top: 20px;
}

.acl-section h4 {
  font-size: var(--text-sm);
  font-weight: 600;
  color: var(--ink);
}

.acl-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 8px;
}

.acl-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 10px;
  border: 1px solid var(--rule);
  border-radius: var(--radius-sm);
  background: var(--paper-raised);
  font-size: var(--text-sm);
}

.acl-row__name {
  flex: 1;
  min-width: 0;
  color: var(--ink);
}

.acl-row__type {
  font-size: var(--text-2xs);
  color: var(--ink-faint);
}

.acl-row__revoke {
  padding: 4px 6px;
  border-radius: var(--radius-xs);
  font-size: var(--text-xs);
  color: var(--danger);
}

.acl-row__revoke:hover {
  background: var(--danger-soft);
}

.acl-inherited {
  padding: 8px 10px;
  border: 1px solid var(--rule);
  border-radius: var(--radius-sm);
  background: var(--paper-sunken);
  font-size: var(--text-xs);
  line-height: 1.7;
  color: var(--ink-soft);
}

.acl-empty {
  font-size: var(--text-xs);
  color: var(--ink-faint);
}

.acl-form {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 8px;
}

.acl-input {
  height: 34px;
  padding: 0 10px;
  border: 1px solid var(--rule);
  border-radius: var(--radius-sm);
  background: var(--paper-raised);
  font-size: var(--text-sm);
  color: var(--ink);
  outline: none;
}

.acl-input:focus {
  border-color: var(--accent);
  box-shadow: 0 0 0 3px var(--accent-soft);
}

.acl-input--level {
  width: 100px;
}

.acl-input--grow {
  min-width: 120px;
  flex: 1;
}

.acl-submit {
  height: 34px;
  padding: 0 16px;
  border-radius: var(--radius-sm);
  background: var(--accent);
  color: var(--paper-raised);
  font-size: var(--text-sm);
}

.acl-submit:hover {
  background: var(--accent-strong);
}

.acl-hint {
  margin-top: 6px;
  font-size: var(--text-xs);
  color: var(--ink-faint);
}
</style>
