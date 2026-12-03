<template>
  <div class="space-y-4">
    <h1 class="text-xl font-semibold">审计日志</h1>
    <div class="flex flex-wrap gap-2">
      <input v-model="filters.action" class="input w-44" placeholder="动作，如 node.create" />
      <input v-model="filters.target_type" class="input w-32" placeholder="对象类型" />
      <input v-model="filters.start" type="date" class="input" />
      <input v-model="filters.end" type="date" class="input" />
      <button class="btn-primary" @click="search">查询</button>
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
      <button class="btn-secondary" :disabled="page <= 1" @click="prevPage">上一页</button>
      <span class="text-slate-500">第 {{ page }} 页，共 {{ total }} 条</span>
      <button class="btn-secondary" :disabled="page * pageSize >= total" @click="nextPage">下一页</button>
    </div>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { adminApi } from '../api/admin'
import { errorMessage } from '../api/client'
import { useUiStore } from '../store/ui'

// 审计日志：筛选与分页
const filters = reactive({ action: '', target_type: '', start: '', end: '' })
const items = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = 20
const ui = useUiStore()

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
    ui.toast(errorMessage(error, '加载审计失败'), 'error')
  }
}

// 条件变更后回到第一页查询
function search() {
  page.value = 1
  load()
}

// 上一页
function prevPage() {
  if (page.value <= 1) return
  page.value -= 1
  load()
}

// 下一页
function nextPage() {
  if (page.value * pageSize >= total.value) return
  page.value += 1
  load()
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
