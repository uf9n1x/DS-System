<template>
  <div class="audit">
    <PageHeader title="审计日志" :meta="`${total} 条`" />

    <form class="audit__filters" @submit.prevent="search">
      <input v-model="filters.action" class="audit__input" placeholder="动作" aria-label="动作" />
      <select v-model="filters.target_type" class="audit__input" aria-label="对象类型">
        <option value="">全部对象</option>
        <option value="node">分类</option>
        <option value="table">资料表</option>
        <option value="document">文档</option>
        <option value="user">用户</option>
      </select>
      <input v-model="filters.start" type="date" class="audit__input" aria-label="开始日期" />
      <input v-model="filters.end" type="date" class="audit__input" aria-label="结束日期" />
      <button type="submit" class="audit__submit">查询</button>
    </form>

    <div v-if="loading" class="audit__skeleton" aria-hidden="true">
      <div v-for="index in 6" :key="index" class="audit__skeleton-row" />
    </div>
    <EmptyState v-else-if="!items.length" text="没有匹配的记录" />
    <ol v-else class="audit__list">
      <li v-for="item in items" :key="item.id" class="audit__item">
        <span class="audit__time">{{ formatTime(item.created_at) }}</span>
        <span class="audit__actor">{{ item.username || '—' }}</span>
        <span class="audit__action">{{ item.action }}</span>
        <span class="audit__target">{{ item.target_type }} · {{ item.target_name || '—' }}</span>
        <span class="audit__ip">{{ item.ip || '—' }}</span>
      </li>
    </ol>

    <div v-if="total > pageSize" class="audit__pager">
      <button type="button" :disabled="page <= 1" @click="goPage(page - 1)">上一页</button>
      <span>{{ page }} / {{ Math.max(1, Math.ceil(total / pageSize)) }}</span>
      <button type="button" :disabled="page * pageSize >= total" @click="goPage(page + 1)">下一页</button>
    </div>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { adminApi } from '../api/admin'
import { errorMessage } from '../api/client'
import { useUiStore } from '../store/ui'
import PageHeader from '../components/PageHeader.vue'
import EmptyState from '../components/EmptyState.vue'

// 审计日志：动作、对象、日期筛选与分页
const filters = reactive({ action: '', target_type: '', start: '', end: '' })
const items = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = 20
const loading = ref(false)
const ui = useUiStore()

// 时间显示
function formatTime(value) {
  return value ? value.replace('T', ' ').slice(0, 19) : '—'
}

// 加载审计
async function load() {
  loading.value = true
  try {
    const params = { page: page.value, page_size: pageSize }
    Object.entries(filters).forEach(([key, value]) => {
      if (value) params[key] = value
    })
    const response = await adminApi.auditLogs(params)
    items.value = response.data.items
    total.value = response.data.total
  } catch (error) {
    ui.toast(errorMessage(error, '加载审计失败'), 'error')
  } finally {
    loading.value = false
  }
}

// 条件变更后回到第一页
function search() {
  page.value = 1
  load()
}

// 翻页
function goPage(target) {
  page.value = target
  load()
}

onMounted(load)
</script>

<style scoped>
.audit {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.audit__filters {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}

.audit__input {
  height: 36px;
  padding: 0 12px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-sm);
  background: rgba(255, 255, 255, 0.82);
  font-size: var(--text-sm);
  color: var(--ink);
  outline: none;
}

.audit__input:focus {
  border-color: var(--accent);
  box-shadow: 0 0 0 4px rgba(47, 124, 246, 0.1);
}

.audit__submit {
  height: 36px;
  padding: 0 16px;
  border-radius: var(--radius-sm);
  background: var(--accent);
  color: #fff;
  font-size: var(--text-sm);
}

.audit__list {
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  background: rgba(255, 255, 255, 0.7);
  overflow: hidden;
}

.audit__item {
  display: grid;
  grid-template-columns: 150px 100px 160px 1fr 120px;
  gap: var(--space-3);
  align-items: center;
  min-height: 44px;
  padding: 0 var(--space-4);
  border-bottom: 1px solid var(--line);
  font-size: var(--text-xs);
}

.audit__item:last-child {
  border-bottom: 0;
}

.audit__item:hover {
  background: rgba(47, 124, 246, 0.03);
}

.audit__time,
.audit__ip {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-faint);
}

.audit__actor {
  color: var(--ink);
}

.audit__action {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--accent);
}

.audit__target {
  overflow: hidden;
  color: var(--ink-soft);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.audit__pager {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: var(--space-2);
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-faint);
}

.audit__pager button {
  height: 32px;
  padding: 0 12px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-sm);
  font-size: var(--text-xs);
  color: var(--ink-soft);
}

.audit__pager button:disabled {
  opacity: 0.4;
}

.audit__skeleton {
  display: flex;
  flex-direction: column;
  gap: 1px;
}

.audit__skeleton-row {
  height: 44px;
  border-radius: var(--radius-sm);
  background: linear-gradient(
    90deg,
    rgba(255, 255, 255, 0.35),
    rgba(255, 255, 255, 0.8),
    rgba(255, 255, 255, 0.35)
  );
  background-size: 200% 100%;
  animation: audit-shimmer 1.4s linear infinite;
}

@media (max-width: 900px) {
  .audit__item {
    grid-template-columns: 1fr auto;
    padding: var(--space-2) var(--space-3);
  }

  .audit__time,
  .audit__actor,
  .audit__ip {
    display: none;
  }
}

@media (prefers-reduced-motion: reduce) {
  .audit__skeleton-row {
    animation: none;
  }
}
</style>
