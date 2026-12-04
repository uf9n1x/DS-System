<template>
  <div class="recycle">
    <PageHeader title="回收站" :meta="`${batches.length} 批`" />

    <EmptyState v-if="!batches.length" text="回收站为空" />
    <div v-else class="recycle__list">
      <article v-for="batch in batches" :key="batch.batch_id" class="batch-card hover-lift">
        <div class="batch-card__main">
          <h2 class="batch-card__name">{{ batch.root_name }}</h2>
          <p class="batch-card__meta">
            {{ batch.node_count }} 个节点 · {{ formatTime(batch.deleted_at) }}
          </p>
        </div>
        <div class="batch-card__actions">
          <button type="button" class="batch-card__restore" @click="restore(batch)">恢复</button>
          <button type="button" class="batch-card__purge" @click="purge(batch)">彻底删除</button>
        </div>
      </article>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { adminApi } from '../api/admin'
import { errorMessage } from '../api/client'
import { useTreeStore } from '../store/tree'
import { useUiStore } from '../store/ui'
import PageHeader from '../components/PageHeader.vue'
import EmptyState from '../components/EmptyState.vue'

// 回收站：批次卡片、整批恢复与输入名称彻底删除
const batches = ref([])
const treeStore = useTreeStore()
const ui = useUiStore()

// 时间显示
function formatTime(value) {
  return value ? value.replace('T', ' ').slice(0, 16) : '—'
}

// 加载批次
async function load() {
  try {
    const response = await adminApi.recycleBin({ page: 1, page_size: 50 })
    batches.value = response.data.batches
  } catch (error) {
    ui.toast(errorMessage(error, '加载回收站失败'), 'error')
  }
}

// 整批恢复
async function restore(batch) {
  const confirmed = await ui.confirm({
    title: '恢复资料',
    message: `恢复“${batch.root_name}”及全部子节点？`,
    confirmText: '恢复',
  })
  if (!confirmed) return
  try {
    await adminApi.restore(batch.batch_id)
    await Promise.all([load(), treeStore.refresh()])
  } catch (error) {
    ui.toast(errorMessage(error, '恢复失败'), 'error')
  }
}

// 彻底删除：输入名称二次确认
async function purge(batch) {
  const confirmed = await ui.confirm({
    title: '彻底删除',
    message: `“${batch.root_name}”将被永久删除，且无法恢复。`,
    confirmText: '继续',
    danger: true,
  })
  if (!confirmed) return
  const name = await ui.prompt({
    title: '彻底删除',
    label: `输入“${batch.root_name}”确认`,
    confirmText: '彻底删除',
  })
  if (name === null) return
  if (name.trim() !== batch.root_name) {
    ui.toast('名称不一致，已取消', 'error')
    return
  }
  try {
    await adminApi.purge(batch.batch_id, name)
    await load()
  } catch (error) {
    ui.toast(errorMessage(error, '删除失败'), 'error')
  }
}

onMounted(load)
</script>

<style scoped>
.recycle {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.recycle__list {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
}

.batch-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-4);
  padding: var(--space-4);
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  background: rgba(255, 255, 255, 0.72);
  transition:
    transform var(--dur-fast) var(--ease-out),
    box-shadow var(--dur-fast) var(--ease-out);
}

.batch-card:hover {
  transform: translateY(-1px);
  box-shadow: var(--shadow-2);
}

.batch-card__name {
  font-size: var(--text-base);
  font-weight: 600;
  color: var(--ink);
}

.batch-card__meta {
  margin-top: 2px;
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-faint);
}

.batch-card__actions {
  display: flex;
  gap: var(--space-2);
}

.batch-card__restore {
  height: 32px;
  padding: 0 14px;
  border-radius: var(--radius-sm);
  background: var(--accent-soft);
  font-size: var(--text-xs);
  color: var(--accent-strong);
  white-space: nowrap;
}

.batch-card__purge {
  height: 32px;
  padding: 0 14px;
  border-radius: var(--radius-sm);
  border: 1px solid rgba(229, 72, 77, 0.24);
  font-size: var(--text-xs);
  color: var(--danger);
  white-space: nowrap;
}

.batch-card__purge:hover {
  background: rgba(229, 72, 77, 0.06);
}

@media (max-width: 767px) {
  .batch-card {
    flex-direction: column;
    align-items: stretch;
    gap: var(--space-3);
  }

  .batch-card__actions {
    justify-content: flex-end;
  }
}
</style>
