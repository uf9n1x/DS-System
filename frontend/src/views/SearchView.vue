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
import { useUiStore } from '../store/ui'
import PermissionBadge from '../components/PermissionBadge.vue'
import EmptyState from '../components/EmptyState.vue'

// 搜索页：分组展示分类、表、文档结果并高亮关键词
const route = useRoute()
const router = useRouter()
const ui = useUiStore()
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
    ui.toast(errorMessage(error, '搜索失败'), 'error')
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
    if (!item.table_id) {
      ui.toast('该资料表缺少元数据，请联系管理员修复', 'error')
      return
    }
    router.push({ name: 'table', params: { tableId: item.table_id } })
  } else {
    if (!item.document_id) {
      ui.toast('该文档缺少元数据，请联系管理员修复', 'error')
      return
    }
    router.push({ name: 'document', params: { documentId: item.document_id } })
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
