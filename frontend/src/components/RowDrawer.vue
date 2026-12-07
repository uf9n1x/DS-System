<template>
  <Teleport to="body">
    <div v-if="visible" class="row-drawer__overlay" @click.self="close" @keydown.esc="close">
      <aside
        ref="drawer"
        class="row-drawer"
        role="dialog"
        aria-modal="true"
        :aria-label="row ? '编辑行' : '新增行'"
        tabindex="-1"
      >
        <header class="row-drawer__head">
          <h2>{{ row ? '编辑行' : '新增行' }}</h2>
          <button type="button" class="row-drawer__close" aria-label="关闭" @click="close">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
              <path d="M6 6l12 12M18 6L6 18" />
            </svg>
          </button>
        </header>

        <div class="row-drawer__body">
          <div v-for="field in fields" :key="field.name" class="row-field">
            <label :for="`row-${field.name}`" class="row-field__label">
              {{ field.display_name }}
              <span v-if="field.is_required" class="row-field__required">必填</span>
            </label>

            <textarea
              v-if="field.field_type === 'textarea'"
              :id="`row-${field.name}`"
              v-model="values[field.name]"
              :data-field="field.name"
              :data-autofocus="field === fields[0] ? '' : undefined"
              class="row-field__control"
              rows="3"
            />
            <select
              v-else-if="field.field_type === 'select'"
              :id="`row-${field.name}`"
              v-model="values[field.name]"
              :data-field="field.name"
              :data-autofocus="field === fields[0] ? '' : undefined"
              class="row-field__control"
            >
              <option value="">—</option>
              <option v-for="option in field.options || []" :key="option" :value="option">
                {{ option }}
              </option>
            </select>
            <select
              v-else-if="field.field_type === 'bool'"
              :id="`row-${field.name}`"
              v-model="values[field.name]"
              :data-field="field.name"
              :data-autofocus="field === fields[0] ? '' : undefined"
              class="row-field__control"
            >
              <option value="">—</option>
              <option :value="true">是</option>
              <option :value="false">否</option>
            </select>
            <input
              v-else
              :id="`row-${field.name}`"
              v-model="values[field.name]"
              :data-field="field.name"
              :data-autofocus="field === fields[0] ? '' : undefined"
              :type="inputType(field.field_type)"
              class="row-field__control"
            />

            <p v-if="errors[field.name]" class="row-field__error">{{ errors[field.name] }}</p>
          </div>
        </div>

        <footer class="row-drawer__foot">
          <button type="button" class="row-drawer__btn row-drawer__btn--ghost" @click="close">
            取消
          </button>
          <button
            type="button"
            class="row-drawer__btn row-drawer__btn--primary"
            data-action="submit"
            :disabled="saving"
            @click="submit"
          >
            {{ saving ? '保存中' : '保存' }}
          </button>
        </footer>
      </aside>
    </div>
  </Teleport>
</template>

<script setup>
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { useFocusTrap } from '../composables/useFocusTrap'
import { useUiStore } from '../store/ui'
import { DIRTY_MESSAGE, useDirtyGuard } from '../utils/dirty'

// 行编辑抽屉：必填即时校验，提交前不改动数据类型
const props = defineProps({
  visible: { type: Boolean, default: false },
  fields: { type: Array, default: () => [] },
  row: { type: Object, default: null },
  saving: { type: Boolean, default: false },
})
const emit = defineEmits(['close', 'submit'])

const values = reactive({})
const errors = reactive({})
const drawer = ref(null)
const dirtyGuard = useDirtyGuard('row-drawer')
// 打开时的 values 快照，用于判断是否有未提交修改
let snapshot = ''

// 焦点陷阱：打开聚焦首个字段，ESC 关闭并归还焦点
useFocusTrap(drawer, computed(() => props.visible), close)

// 打开或切换行时重置草稿
watch(
  () => [props.visible, props.row],
  () => {
    if (!props.visible) return
    Object.keys(values).forEach((key) => delete values[key])
    Object.keys(errors).forEach((key) => delete errors[key])
    props.fields.forEach((field) => {
      values[field.name] = props.row ? props.row[field.name] ?? '' : ''
    })
    snapshot = JSON.stringify(values)
    dirtyGuard.register()
  },
  { immediate: true }
)

// 抽屉关闭时注销脏标记；打开期间任何字段变化都同步到全局脏状态
watch(
  () => props.visible,
  (visible) => {
    if (!visible) dirtyGuard.unregister()
  }
)

watch(
  values,
  () => {
    if (!props.visible) return
    if (JSON.stringify(values) !== snapshot) {
      dirtyGuard.markDirty()
    } else if (dirtyGuard.isDirty()) {
      dirtyGuard.markClean()
    }
  },
  { deep: true }
)

// 输入类型映射
function inputType(fieldType) {
  return {
    int: 'number',
    decimal: 'number',
    date: 'date',
    datetime: 'datetime-local',
  }[fieldType] || 'text'
}

// 必填校验
function validate() {
  Object.keys(errors).forEach((key) => delete errors[key])
  props.fields.forEach((field) => {
    if (!field.is_required) return
    const value = values[field.name]
    if (value === null || value === undefined || String(value).trim() === '') {
      errors[field.name] = '必填'
    }
  })
  return Object.keys(errors).length === 0
}

// 提交草稿：提交本身即保存，不需要“放弃修改”确认；父组件成功后关闭抽屉
function submit() {
  if (!validate()) return
  emit('submit', { ...values })
}

// 关闭抽屉：保存中禁止关闭；有改动时先确认，取消则留在抽屉
async function close() {
  if (props.saving) return
  if (JSON.stringify(values) !== snapshot) {
    const confirmed = await useUiStore().confirm({
      title: '未保存的修改',
      message: DIRTY_MESSAGE,
      confirmText: '放弃修改离开',
      cancelText: '留在本页',
    })
    if (!confirmed) return
  }
  dirtyGuard.unregister()
  emit('close')
}

// 组件卸载时确保不残留全局脏标记
onBeforeUnmount(() => dirtyGuard.unregister())
</script>

<style scoped>
.row-drawer__overlay {
  position: fixed;
  inset: 0;
  z-index: 120;
  display: flex;
  justify-content: flex-end;
  background: rgba(11, 27, 51, 0.22);
  backdrop-filter: blur(2px);
}

.row-drawer {
  display: flex;
  width: min(440px, 92vw);
  height: 100%;
  flex-direction: column;
  border-left: 1px solid var(--glass-border);
  background: var(--glass-strong);
  box-shadow: var(--shadow-3);
  backdrop-filter: blur(24px) saturate(150%);
  animation: row-in var(--dur-base) var(--ease-out);
}

.row-drawer__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: var(--space-5) var(--space-5) var(--space-3);
}

.row-drawer__head h2 {
  font-size: var(--text-lg);
  font-weight: 700;
}

.row-drawer__close {
  display: grid;
  width: 34px;
  height: 34px;
  place-items: center;
  border-radius: var(--radius-sm);
  color: var(--ink-soft);
}

.row-drawer__close:hover {
  background: rgba(255, 255, 255, 0.75);
}

.row-drawer__close svg {
  width: 17px;
  height: 17px;
}

.row-drawer__body {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: var(--space-4);
  overflow-y: auto;
  padding: var(--space-2) var(--space-5) var(--space-5);
}

.row-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.row-field__label {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: var(--text-xs);
  color: var(--ink-soft);
}

.row-field__required {
  padding: 1px 6px;
  border-radius: var(--radius-pill);
  background: rgba(229, 72, 77, 0.1);
  font-size: 10px;
  color: var(--danger);
}

.row-field__control {
  width: 100%;
  min-height: 44px;
  padding: 10px 14px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-sm);
  background: rgba(255, 255, 255, 0.9);
  font-family: var(--font-body);
  font-size: var(--text-sm);
  color: var(--ink);
  outline: none;
  transition:
    border-color var(--dur-fast) ease,
    box-shadow var(--dur-fast) ease;
}

.row-field__control:focus {
  border-color: var(--accent);
  box-shadow: 0 0 0 4px rgba(47, 124, 246, 0.12);
}

.row-field__error {
  font-size: 11px;
  color: var(--danger);
}

.row-drawer__foot {
  display: flex;
  justify-content: flex-end;
  gap: var(--space-2);
  padding: var(--space-4) var(--space-5);
  border-top: 1px solid var(--line);
}

.row-drawer__btn {
  height: 40px;
  padding: 0 18px;
  border-radius: var(--radius-sm);
  font-size: var(--text-sm);
}

.row-drawer__btn--ghost {
  border: 1px solid var(--line-strong);
  color: var(--ink-soft);
}

.row-drawer__btn--primary {
  background: var(--accent);
  color: #fff;
}

.row-drawer__btn--primary:hover:not(:disabled) {
  background: var(--accent-strong);
}

.row-drawer__btn:disabled {
  opacity: 0.55;
}

@keyframes row-in {
  from { transform: translateX(28px); opacity: 0; }
  to { transform: none; opacity: 1; }
}

@media (prefers-reduced-motion: reduce) {
  .row-drawer { animation: none; }
}
</style>
