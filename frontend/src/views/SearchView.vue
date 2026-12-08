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
      <section class="search__group">
        <header class="search__group-head">
          <h2>分类</h2>
          <span>{{ result.categories.length }}</span>
        </header>
        <div v-if="result.categories.length" class="search__results">
          <button
            v-for="item in result.categories"
            :key="`category-${item.id}`"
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

      <section class="search__group">
        <header class="search__group-head">
          <h2>资料表</h2>
          <span>
            {{ tableGroups.length }} 张表
            <template v-if="tableRowTotal"> · {{ tableRowTotal }} 行命中</template>
          </span>
        </header>
        <div v-if="tableGroups.length" class="search__results">
          <button
            v-for="group in tableGroups"
            :key="group.key"
            type="button"
            class="search__result search__result--table"
            @click="open(group)"
          >
            <span class="search__result-head">
              <span class="search__result-title">{{ group.title }}</span>
              <span class="search__table-badge">资料表</span>
              <span v-if="group.row_match_count" class="search__result-count">
                命中 {{ group.row_match_count }} 行
              </span>
            </span>
            <span v-if="group.rows.length" class="search__row-list">
              <span
                v-for="row in group.rows"
                :key="row.row_id"
                class="search__row"
              >
                <span class="search__row-field">{{ row.field || '内容' }}</span>
                <span class="search__result-snippet" v-html="highlight(row.snippet)"></span>
              </span>
            </span>
            <span v-else class="search__result-snippet">表名命中</span>
            <span v-if="group.row_truncated" class="search__more">
              仅显示前 {{ group.row_limit }} 条，打开资料表查看全部
            </span>
          </button>
        </div>
        <p v-else class="search__empty">无结果</p>
      </section>

      <section class="search__group">
        <header class="search__group-head">
          <h2>文档</h2>
          <span>{{ result.documents.length }}</span>
        </header>
        <div v-if="result.documents.length" class="search__results">
          <button
            v-for="item in result.documents"
            :key="`document-${item.id}`"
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

const tableGroups = computed(() => {
  const map = new Map()
  const limit = result.value.table_row_limit || 5
  for (const item of result.value.tables || []) {
    const key = item.table_id ? `table-${item.table_id}` : `node-${item.id}`
    let group = map.get(key)
    if (!group) {
      group = {
        key,
        id: item.id,
        title: item.title,
        node_type: 'table',
        table_id: item.table_id,
        permission: item.permission,
        rows: [],
        row_match_count: 0,
        row_limit: item.row_limit || limit,
        row_truncated: false,
        name_match: false,
      }
      map.set(key, group)
    }
    if (item.match === 'row') {
      group.rows.push(item)
    } else {
      group.name_match = true
    }
    group.row_match_count = Math.max(
      group.row_match_count,
      Number(item.row_match_count) || 0,
    )
    group.row_truncated = group.row_truncated || Boolean(item.row_truncated)
  }
  return Array.from(map.values())
})

const tableRowTotal = computed(() => (
  tableGroups.value.reduce((total, group) => total + group.row_match_count, 0)
))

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
  padding: 4px 5px 4px 14px;
  border: 1px solid var(--rule);
  border-radius: var(--radius-md);
  background: var(--paper-raised);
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
  border-radius: var(--radius-sm);
  background: var(--accent);
  color: var(--paper-raised);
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
  border-radius: var(--radius-sm);
  background: var(--paper-raised);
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
  background: var(--paper-hover);
}

.search__result-title {
  font-size: var(--text-sm);
  color: var(--ink);
}

.search__result-head {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 8px;
}

.search__table-badge {
  padding: 0 5px;
  border: 1px solid var(--rule-strong);
  border-radius: var(--radius-xs);
  font-family: var(--font-mono);
  font-size: 9px;
  line-height: 15px;
  color: var(--ink-soft);
}

.search__result-count {
  font-family: var(--font-mono);
  font-size: 10px;
  color: var(--ink-faint);
}

.search__row-list {
  display: flex;
  flex-direction: column;
  gap: 5px;
  margin-top: 4px;
}

.search__row {
  display: flex;
  align-items: baseline;
  gap: 8px;
  min-width: 0;
  padding-left: 8px;
  border-left: 2px solid var(--paper-sunken);
}

.search__row-field {
  flex: none;
  min-width: 46px;
  font-family: var(--font-mono);
  font-size: 10px;
  color: var(--ink-faint);
}

.search__row .search__result-snippet {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.search__more {
  margin-top: 2px;
  font-size: 10px;
  color: var(--accent-strong);
}

.search__result-snippet {
  font-size: 11px;
  color: var(--ink-soft);
}

.search__result-snippet :deep(mark) {
  border-radius: 2px;
  background: var(--accent-soft);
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
    var(--paper-sunken),
    var(--paper-raised),
    var(--paper-sunken)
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
