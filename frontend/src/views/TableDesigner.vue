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
import { onMounted, ref } from 'vue'
import { tablesApi } from '../api/tables'
import { errorMessage } from '../api/client'
import { useTableStore } from '../store/table'
import { useUiStore } from '../store/ui'

// 字段设计页：加字段、改显示名/类型、软删字段
const props = defineProps({ tableId: { type: String, required: true } })
const store = useTableStore()
const ui = useUiStore()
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
    ui.toast('结构已保存', 'success')
  } catch (error) {
    ui.toast(errorMessage(error, '保存结构失败'), 'error')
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
