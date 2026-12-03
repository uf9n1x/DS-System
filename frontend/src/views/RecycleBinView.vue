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
import { useUiStore } from '../store/ui'
import EmptyState from '../components/EmptyState.vue'

// 回收站：整批恢复与彻底删除
const batches = ref([])
const treeStore = useTreeStore()
const ui = useUiStore()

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
    message: `恢复“${batch.root_name}”及其全部子节点？`,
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
  const name = await ui.prompt({
    title: '彻底删除',
    label: `此操作不可恢复，请输入“${batch.root_name}”确认`,
    placeholder: batch.root_name,
    confirmText: '彻底删除',
  })
  if (name === null) return
  try {
    await adminApi.purge(batch.batch_id, name)
    await load()
  } catch (error) {
    ui.toast(errorMessage(error, '删除失败'), 'error')
  }
}

onMounted(load)
</script>
