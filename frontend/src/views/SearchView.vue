<template>
  <div class="search">
    <form class="search__bar" @submit.prevent="search">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
        <path d="M21 21l-4.35-4.35M17 10.5a6.5 6.5 0 11-13 0 6.5 6.5 0 0113 0z" />
      </svg>
      <input
        v-model="keyword"
        class="search__input"
        placeholder="搜索分类、资料表、文档"
        aria-label="搜索"
      />
      <button type="submit" class="search__submit">搜索</button>
    </form>

    <div v-if="loading" class="search__loading" aria-hidden="true">
      <div v-for="index in 3" :key="index" class="search__skeleton" />
    </div>
    <template v-else>
      <section v-for="group in groups" :key="group.key" class="search__group">
        <header class="search__group-head">
          <h2>{{ group.label }}</h2>
          <span>{{ group.items.length }}</span>
        </header>
        <div v-if="group.items.length" class="search__results">
          <button
            v-for="item in group.items"
            :key="`${group.key}-${item.id}`"
            type="button"
            class="search__result"
            @click="open(item)"
          >
            <span class="search__result-title">{{ item.title }}</span>
            <span class="search__result-snippet" v-html="highlight(item.snippet)"></span>
          </button>
        </div>
        <p v-else class="search__empty">无结果</p>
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

// 搜索页：按分类、资料表、文档分组展示并高亮命中词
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
    (match) => `<mark>${match}</mark>`
  )
}

// 打开搜索结果
function open(item) {
  if (item.node_type === 'category') {
    router.push({ name: 'category', params: { nodeId: item.id } })
  } else if (item.node_type === 'table') {
    if (!item.table_id) {
      ui.toast('资料表元数据缺失', 'error')
      return
    }
    router.push({ name: 'table', params: { tableId: item.table_id } })
  } else {
    if (!item.document_id) {
      ui.toast('文档元数据缺失', 'error')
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
.search {
  display: flex;
  flex-direction: column;
  gap: var(--space-5);
}

.search__bar {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  padding: 5px 6px 5px 14px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-pill);
  background: rgba(255, 255, 255, 0.85);
}

.search__bar svg {
  width: 18px;
  height: 18px;
  color: var(--ink-faint);
}

.search__input {
  flex: 1;
  height: 38px;
  border: 0;
  background: transparent;
  font-size: var(--text-base);
  color: var(--ink);
  outline: none;
}

.search__submit {
  height: 38px;
  padding: 0 20px;
  border-radius: var(--radius-pill);
  background: var(--accent);
  color: #fff;
  font-size: var(--text-sm);
}

.search__group-head {
  display: flex;
  align-items: baseline;
  gap: var(--space-2);
  margin-bottom: var(--space-2);
}

.search__group-head h2 {
  font-size: var(--text-sm);
  font-weight: 600;
  color: var(--ink);
}

.search__group-head span {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-faint);
}

.search__results {
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  background: rgba(255, 255, 255, 0.7);
  overflow: hidden;
}

.search__result {
  display: flex;
  width: 100%;
  flex-direction: column;
  gap: 2px;
  padding: 12px var(--space-4);
  border-bottom: 1px solid var(--line);
  text-align: left;
}

.search__result:last-child {
  border-bottom: 0;
}

.search__result:hover {
  background: rgba(47, 124, 246, 0.04);
}

.search__result-title {
  font-size: var(--text-sm);
  color: var(--ink);
}

.search__result-snippet {
  font-size: 11px;
  color: var(--ink-soft);
}

.search__result-snippet :deep(mark) {
  border-radius: 2px;
  background: rgba(47, 124, 246, 0.16);
  color: var(--accent-strong);
}

.search__empty {
  padding: var(--space-3) 0;
  font-size: var(--text-xs);
  color: var(--ink-faint);
}

.search__skeleton {
  height: 56px;
  border-radius: var(--radius-sm);
  background: linear-gradient(
    90deg,
    rgba(255, 255, 255, 0.35),
    rgba(255, 255, 255, 0.8),
    rgba(255, 255, 255, 0.35)
  );
  background-size: 200% 100%;
  animation: search-shimmer 1.4s linear infinite;
}

.search__loading {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
}

@keyframes search-shimmer {
  from { background-position: 200% 0; }
  to { background-position: -200% 0; }
}

@media (prefers-reduced-motion: reduce) {
  .search__skeleton {
    animation: none;
  }
}
</style>
