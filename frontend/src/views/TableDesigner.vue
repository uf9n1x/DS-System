<template>
  <div class="designer">
    <header class="designer__head">
      <div>
        <button type="button" class="designer__back" @click="goBack">返回</button>
        <h1 class="designer__title">{{ store.meta?.display_name || '字段设计' }}</h1>
      </div>
      <div class="designer__actions">
        <button type="button" class="button pressable button--ghost" @click="addField">添加字段</button>
        <button type="button" class="button pressable button--primary" :disabled="saving" @click="save">
          {{ saving ? '保存中' : '保存' }}
        </button>
      </div>
    </header>

    <div class="designer__body">
      <nav class="designer__list" aria-label="字段列表">
        <button
          v-for="(field, index) in fields"
          :key="field.id || `new-${index}`"
          type="button"
          class="designer__item"
          :class="{ 'is-active': index === activeIndex }"
          @click="activeIndex = index"
        >
          <span class="designer__item-order">{{ String(index + 1).padStart(2, '0') }}</span>
          <span class="designer__item-name">{{ field.display_name || '未命名字段' }}</span>
          <span class="designer__item-type">{{ typeLabel(field.field_type) }}</span>
        </button>
        <p v-if="!fields.length" class="designer__empty">暂无字段</p>
      </nav>

      <section v-if="activeField" class="designer__panel">
        <div class="designer__panel-head">
          <h2>字段设置</h2>
          <button
            v-if="activeField.id"
            type="button"
            class="designer__remove"
            @click="markDelete(activeField)"
          >
            删除字段
          </button>
        </div>

        <label class="designer__label" for="field-name">显示名</label>
        <input
          id="field-name"
          v-model="activeField.display_name"
          class="designer__control"
        />

        <label class="designer__label" for="field-type">类型</label>
        <select
          id="field-type"
          v-model="activeField.field_type"
          class="designer__control"
        >
          <option
            v-for="type in typeOptions"
            :key="type.value"
            :value="type.value"
            :disabled="type.disabled"
          >
            {{ type.label }}
          </option>
        </select>
        <p v-if="activeField.id" class="designer__hint">
          仅支持无损转换；有损目标请新建字段后迁移
        </p>

        <label v-if="activeField.field_type === 'select'" class="designer__label" for="field-options">
          选项
        </label>
        <input
          v-if="activeField.field_type === 'select'"
          id="field-options"
          v-model="activeField.optionsText"
          class="designer__control"
          placeholder="用逗号分隔"
        />

        <label class="designer__switch">
          <input v-model="activeField.is_required" type="checkbox" />
          <span>必填</span>
        </label>
      </section>

      <section v-else class="designer__panel designer__panel--empty">
        <p>选择左侧字段进行编辑</p>
      </section>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { tablesApi } from '../api/tables'
import { errorMessage } from '../api/client'
import { useTableStore } from '../store/table'
import { useUiStore } from '../store/ui'

// 字段设计页：左侧字段列表、右侧字段配置、顶部保存
const props = defineProps({ tableId: { type: String, required: true } })
const router = useRouter()
const store = useTableStore()
const ui = useUiStore()
const fields = ref([])
const deletedIds = ref([])
const activeIndex = ref(0)
const saving = ref(false)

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

// 与后端 SAFE_TRANSITIONS 保持一致的无损转换白名单
const SAFE_TRANSITIONS = {
  text: ['textarea'],
  int: ['decimal', 'text'],
  decimal: ['text'],
  bool: ['text'],
  date: ['datetime'],
}

const activeField = computed(() => fields.value[activeIndex.value] || null)

// 已有字段只允许选择自身与无损目标；有损目标置灰并给出提示
const typeOptions = computed(() => (
  fieldTypes.map((type) => {
    if (!activeField.value?.id) return type
    const current = activeField.value.original_type || activeField.value.field_type
    const safe = SAFE_TRANSITIONS[current] || []
    return {
      ...type,
      disabled: type.value !== current && !safe.includes(type.value),
    }
  })
))

// 类型中文名
function typeLabel(value) {
  return fieldTypes.find((type) => type.value === value)?.label || value
}

// 加载字段
async function load() {
  await store.loadMeta(props.tableId)
  if (store.meta.permission !== 'manage') {
    ui.toast('只有可管理用户才能修改字段设计', 'error')
    router.replace({ name: 'table', params: { tableId: props.tableId } })
    return
  }
  fields.value = store.meta.fields.map((field) => ({
    ...field,
    original_type: field.field_type,
    optionsText: (field.options || []).join(','),
  }))
  activeIndex.value = 0
}

// 追加新字段并选中
function addField() {
  fields.value.push({
    display_name: '',
    field_type: 'text',
    is_required: false,
    optionsText: '',
  })
  activeIndex.value = fields.value.length - 1
}

// 标记软删
function markDelete(field) {
  deletedIds.value.push(field.id)
  fields.value = fields.value.filter((item) => item.id !== field.id)
  activeIndex.value = Math.max(0, Math.min(activeIndex.value, fields.value.length - 1))
}

// 保存结构变更
async function save() {
  const existing = fields.value.filter((field) => field.id)
  const added = fields.value.filter((field) => !field.id && field.display_name.trim())
  saving.value = true
  try {
    await tablesApi.update(props.tableId, {
      version: store.meta.version,
      add_fields: added.map((field) => ({
        display_name: field.display_name,
        field_type: field.field_type,
        is_required: field.is_required,
        options: field.field_type === 'select'
          ? field.optionsText.split(/[,，]/).map((item) => item.trim()).filter(Boolean)
          : [],
      })),
      change_fields: existing.map((field) => ({
        id: field.id,
        display_name: field.display_name,
        field_type: field.field_type,
        is_required: field.is_required,
        options: field.field_type === 'select'
          ? field.optionsText.split(/[,，]/).map((item) => item.trim()).filter(Boolean)
          : [],
      })),
      delete_field_ids: deletedIds.value,
    })
    deletedIds.value = []
    await load()
    ui.toast('结构已保存', 'success')
  } catch (error) {
    ui.toast(errorMessage(error, '保存结构失败'), 'error')
  } finally {
    saving.value = false
  }
}

// 返回资料表
function goBack() {
  router.push({ name: 'table', params: { tableId: props.tableId } })
}

onMounted(load)
</script>

<style scoped>
.designer {
  display: flex;
  flex-direction: column;
  gap: var(--space-5);
}

.designer__head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
}

.designer__back {
  font-size: var(--text-xs);
  color: var(--ink-faint);
}

.designer__back:hover {
  color: var(--accent);
}

.designer__title {
  margin-top: 4px;
  font-size: var(--text-2xl);
  font-weight: 700;
  letter-spacing: -0.03em;
}

.designer__actions {
  display: flex;
  gap: var(--space-2);
}

.button {
  height: 40px;
  padding: 0 16px;
  border-radius: var(--radius-sm);
  font-size: var(--text-sm);
  font-weight: 500;
}

.button--ghost {
  border: 1px solid var(--line-strong);
  color: var(--ink-soft);
}

.button--primary {
  background: var(--accent);
  color: #fff;
}

.button--primary:hover:not(:disabled) {
  background: var(--accent-strong);
}

.button:disabled {
  opacity: 0.55;
}

.designer__body {
  display: grid;
  grid-template-columns: minmax(220px, 280px) 1fr;
  gap: var(--space-4);
  align-items: start;
}

.designer__list {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: var(--space-2);
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  background: rgba(255, 255, 255, 0.55);
}

.designer__item {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  padding: 9px 10px;
  border-radius: var(--radius-sm);
  text-align: left;
  transition: background-color var(--dur-fast) ease;
}

.designer__item:hover {
  background: rgba(255, 255, 255, 0.8);
}

.designer__item.is-active {
  background: var(--accent-soft);
}

.designer__item-order {
  font-family: var(--font-mono);
  font-size: 10px;
  color: var(--ink-faint);
}

.designer__item-name {
  flex: 1;
  overflow: hidden;
  font-size: var(--text-sm);
  color: var(--ink);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.designer__item-type {
  font-size: 10px;
  color: var(--ink-faint);
}

.designer__empty {
  padding: var(--space-4);
  font-size: var(--text-xs);
  color: var(--ink-faint);
}

.designer__panel {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  padding: var(--space-5);
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  background: rgba(255, 255, 255, 0.7);
}

.designer__panel--empty {
  min-height: 200px;
  align-items: center;
  justify-content: center;
  font-size: var(--text-sm);
  color: var(--ink-faint);
}

.designer__panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: var(--space-2);
}

.designer__panel-head h2 {
  font-size: var(--text-base);
  font-weight: 600;
}

.designer__remove {
  font-size: var(--text-xs);
  color: var(--danger);
}

.designer__label {
  margin-top: var(--space-2);
  font-size: var(--text-xs);
  color: var(--ink-soft);
}

.designer__control {
  width: 100%;
  height: 42px;
  padding: 0 12px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-sm);
  background: rgba(255, 255, 255, 0.9);
  font-size: var(--text-sm);
  color: var(--ink);
  outline: none;
}

.designer__control:focus {
  border-color: var(--accent);
  box-shadow: 0 0 0 4px rgba(47, 124, 246, 0.1);
}

.designer__control:disabled {
  opacity: 0.6;
}

.designer__hint {
  font-size: 11px;
  color: var(--ink-faint);
}

.designer__switch {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  margin-top: var(--space-3);
  font-size: var(--text-sm);
  color: var(--ink-soft);
}

@media (max-width: 767px) {
  .designer__body {
    grid-template-columns: 1fr;
  }
}
</style>
