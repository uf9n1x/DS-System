<template>
  <Teleport to="body">
    <div
      v-if="visible"
      class="wizard-overlay"
      @click.self="close"
      @keydown.esc="close"
    >
      <aside
        ref="drawer"
        class="wizard"
        role="dialog"
        aria-modal="true"
        aria-label="新建资料表"
        tabindex="-1"
      >
        <header class="wizard__head">
          <div>
            <p class="wizard__eyebrow">新建资料表</p>
            <h2 class="wizard__title">{{ stepTitle }}</h2>
          </div>
          <button type="button" class="wizard__close" aria-label="关闭" @click="close">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
              <path d="M6 6l12 12M18 6L6 18" />
            </svg>
          </button>
        </header>

        <ol class="wizard__steps">
          <li
            v-for="(step, index) in steps"
            :key="step.key"
            class="wizard__step"
            :class="{
              'is-active': index === stepIndex,
              'is-done': index < stepIndex,
            }"
          >
            <span class="wizard__step-index">{{ String(index + 1).padStart(2, '0') }}</span>
            <span>{{ step.label }}</span>
          </li>
        </ol>

        <div class="wizard__body">
          <section v-if="stepIndex === 0" class="wizard__section">
            <label class="wizard__label" for="wizard-name">表名</label>
            <input
              id="wizard-name"
              ref="nameInput"
              v-model="draft.name"
              data-autofocus
              class="wizard__input"
              placeholder="例如：合同台账"
              @keyup.enter="next"
            />

            <div class="wizard__switch">
              <button
                v-for="mode in modes"
                :key="mode.value"
                type="button"
                class="wizard__switch-item"
                :class="{ 'is-active': draft.mode === mode.value }"
                @click="draft.mode = mode.value"
              >
                {{ mode.label }}
              </button>
            </div>

            <template v-if="draft.mode === 'import'">
              <label class="wizard__drop">
                <input type="file" accept=".xlsx,.csv" class="sr-only" @change="onPreviewFile" />
                <span>{{ draft.file ? draft.file.name : '选择 Excel / CSV' }}</span>
              </label>
              <p v-if="draft.preview.length" class="wizard__hint">
                已识别 {{ draft.preview.length }} 列
              </p>
            </template>
          </section>

          <section v-else-if="stepIndex === 1" class="wizard__section">
            <template v-if="draft.mode === 'design'">
              <div
                v-for="(field, index) in draft.fields"
                :key="index"
                class="field-row"
              >
                <span class="field-row__order">{{ String(index + 1).padStart(2, '0') }}</span>
                <input
                  v-model="field.display_name"
                  class="wizard__input field-row__name"
                  placeholder="字段名"
                />
                <select v-model="field.field_type" class="wizard__select field-row__type">
                  <option v-for="type in fieldTypes" :key="type.value" :value="type.value">
                    {{ type.label }}
                  </option>
                </select>
                <div class="field-row__actions">
                  <button
                    type="button"
                    class="icon-button"
                    aria-label="上移"
                    :disabled="index === 0"
                    @click="moveField(index, -1)"
                  >
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
                      <path d="M6 14l6-6 6 6" />
                    </svg>
                  </button>
                  <button
                    type="button"
                    class="icon-button"
                    aria-label="下移"
                    :disabled="index === draft.fields.length - 1"
                    @click="moveField(index, 1)"
                  >
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
                      <path d="M6 10l6 6 6-6" />
                    </svg>
                  </button>
                  <button
                    type="button"
                    class="icon-button icon-button--danger"
                    aria-label="删除"
                    @click="removeField(index)"
                  >
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
                      <path d="M6 6l12 12M18 6L6 18" />
                    </svg>
                  </button>
                </div>
                <div v-if="field.field_type === 'select'" class="field-row__options">
                  <input
                    v-model="field.optionsText"
                    class="wizard__input"
                    placeholder="选项，用逗号分隔"
                  />
                </div>
              </div>

              <button type="button" class="wizard__add" @click="addField">添加字段</button>
            </template>

            <template v-else>
              <div v-if="draft.preview.length" class="preview-list">
                <div v-for="column in draft.preview" :key="column.display_name" class="preview-list__row">
                  <span class="preview-list__name">{{ column.display_name }}</span>
                  <span class="preview-list__type">{{ typeLabel(column.field_type) }}</span>
                </div>
              </div>
              <p v-else class="wizard__hint">请先选择文件</p>
            </template>
          </section>

          <section v-else class="wizard__section">
            <dl class="summary">
              <div class="summary__row">
                <dt>表名</dt>
                <dd>{{ draft.name || '—' }}</dd>
              </div>
              <div class="summary__row">
                <dt>方式</dt>
                <dd>{{ draft.mode === 'design' ? '字段设计' : '文件导入' }}</dd>
              </div>
              <div class="summary__row">
                <dt>字段</dt>
                <dd>{{ summaryFieldCount }}</dd>
              </div>
            </dl>
            <div v-if="draft.mode === 'design'" class="summary__fields">
              <span
                v-for="field in validFields"
                :key="field.display_name"
                class="summary__chip"
              >
                {{ field.display_name }}
                <span>{{ typeLabel(field.field_type) }}</span>
              </span>
            </div>
          </section>
        </div>

        <footer class="wizard__foot">
          <button
            v-if="stepIndex > 0"
            type="button"
            class="wizard__btn wizard__btn--ghost"
            @click="stepIndex -= 1"
          >
            上一步
          </button>
          <button
            v-if="stepIndex < steps.length - 1"
            type="button"
            class="wizard__btn wizard__btn--primary"
            @click="next"
          >
            下一步
          </button>
          <button
            v-else
            type="button"
            class="wizard__btn wizard__btn--primary"
            :disabled="saving"
            @click="submit"
          >
            {{ saving ? '创建中' : '创建' }}
          </button>
        </footer>
      </aside>
    </div>
  </Teleport>
</template>

<script setup>
import { computed, nextTick, reactive, ref, watch } from 'vue'
import { useFocusTrap } from '../composables/useFocusTrap'

// 建表抽屉：基本信息、字段设计、预览三步
const props = defineProps({
  visible: { type: Boolean, default: false },
  saving: { type: Boolean, default: false },
  previewColumns: { type: Array, default: () => [] },
})
const emit = defineEmits(['close', 'preview', 'submit'])

const steps = [
  { key: 'basic', label: '基本信息' },
  { key: 'fields', label: '字段设计' },
  { key: 'review', label: '预览' },
]
const modes = [
  { value: 'design', label: '字段设计' },
  { value: 'import', label: '文件导入' },
]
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

const stepIndex = ref(0)
const nameInput = ref(null)
const drawer = ref(null)
const draft = reactive({
  name: '',
  mode: 'design',
  fields: [],
  file: null,
  preview: [],
})

const stepTitle = computed(() => steps[stepIndex.value].label)
const validFields = computed(() => draft.fields.filter((field) => field.display_name.trim()))
const summaryFieldCount = computed(() => (
  draft.mode === 'design' ? validFields.value.length : draft.preview.length
))

// 焦点陷阱：ESC 关闭抽屉并归还焦点
useFocusTrap(drawer, computed(() => props.visible), close)

// 打开时重置为空白草稿并聚焦表名
watch(() => props.visible, async (visible) => {
  if (!visible) return
  stepIndex.value = 0
  draft.name = ''
  draft.mode = 'design'
  draft.fields = [createField()]
  draft.file = null
  draft.preview = []
  await nextTick()
  nameInput.value?.focus()
})

// 同步导入预览列
watch(() => props.previewColumns, (columns) => {
  draft.preview = columns || []
})

// 生成一个空字段
function createField() {
  return { display_name: '', field_type: 'text', optionsText: '' }
}

// 追加字段
function addField() {
  draft.fields.push(createField())
}

// 删除字段，至少保留一行
function removeField(index) {
  if (draft.fields.length === 1) return
  draft.fields.splice(index, 1)
}

// 调整字段顺序
function moveField(index, offset) {
  const target = index + offset
  if (target < 0 || target >= draft.fields.length) return
  const [field] = draft.fields.splice(index, 1)
  draft.fields.splice(target, 0, field)
}

// 类型中文名
function typeLabel(value) {
  return fieldTypes.find((type) => type.value === value)?.label || value
}

// 选择导入文件，交给父组件解析
function onPreviewFile(event) {
  const file = event.target.files?.[0]
  if (!file) return
  draft.file = file
  if (!draft.name) {
    draft.name = file.name.replace(/\.(xlsx|csv)$/i, '')
  }
  emit('preview', file)
}

// 进入下一步，先校验当前步骤
function next() {
  if (stepIndex.value === 0 && !draft.name.trim()) return
  if (stepIndex.value === 1 && draft.mode === 'design' && !validFields.value.length) return
  if (stepIndex.value === 1 && draft.mode === 'import' && !draft.file) return
  stepIndex.value = Math.min(stepIndex.value + 1, steps.length - 1)
}

// 提交草稿，选项字段拆分为数组
function submit() {
  const fields = validFields.value.map((field) => ({
    display_name: field.display_name.trim(),
    field_type: field.field_type,
    options: field.field_type === 'select'
      ? field.optionsText.split(/[,，]/).map((item) => item.trim()).filter(Boolean)
      : [],
  }))
  emit('submit', {
    mode: draft.mode,
    name: draft.name.trim(),
    fields,
    file: draft.file,
  })
}

// 关闭抽屉
function close() {
  emit('close')
}
</script>

<style scoped>
.wizard-overlay {
  position: fixed;
  inset: 0;
  z-index: 120;
  display: flex;
  justify-content: flex-end;
  background: rgba(11, 27, 51, 0.22);
  backdrop-filter: blur(2px);
}

.wizard {
  display: flex;
  width: min(560px, 100vw);
  height: 100%;
  flex-direction: column;
  border-left: 1px solid var(--glass-border);
  background: var(--glass-strong);
  box-shadow: var(--shadow-3);
  backdrop-filter: blur(24px) saturate(150%);
  animation: drawer-in var(--dur-base) var(--ease-out);
}

.wizard__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  padding: var(--space-6) var(--space-6) var(--space-4);
}

.wizard__eyebrow {
  font-family: var(--font-mono);
  font-size: 11px;
  letter-spacing: 0.18em;
  color: var(--ink-faint);
}

.wizard__title {
  margin-top: 6px;
  font-size: var(--text-xl);
  font-weight: 700;
  color: var(--ink);
}

.wizard__close {
  display: grid;
  width: 36px;
  height: 36px;
  place-items: center;
  border-radius: var(--radius-sm);
  color: var(--ink-soft);
  transition: background-color var(--dur-fast) ease;
}

.wizard__close:hover {
  background: rgba(255, 255, 255, 0.7);
}

.wizard__close svg {
  width: 18px;
  height: 18px;
}

.wizard__steps {
  display: flex;
  gap: var(--space-2);
  padding: 0 var(--space-6) var(--space-4);
  list-style: none;
}

.wizard__step {
  display: flex;
  flex: 1;
  align-items: center;
  gap: 8px;
  padding-bottom: 10px;
  border-bottom: 1px solid var(--line);
  font-size: var(--text-xs);
  color: var(--ink-faint);
}

.wizard__step.is-active {
  border-bottom-color: var(--accent);
  color: var(--accent-strong);
}

.wizard__step.is-done {
  border-bottom-color: var(--edge);
  color: var(--ink-soft);
}

.wizard__step-index {
  font-family: var(--font-mono);
  font-size: 10px;
}

.wizard__body {
  flex: 1;
  overflow-y: auto;
  padding: var(--space-2) var(--space-6) var(--space-6);
}

.wizard__section {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
}

.wizard__label {
  font-size: var(--text-xs);
  color: var(--ink-soft);
}

.wizard__input,
.wizard__select {
  width: 100%;
  height: 44px;
  padding: 0 14px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-sm);
  background: rgba(255, 255, 255, 0.86);
  font-size: var(--text-sm);
  color: var(--ink);
  outline: none;
  transition:
    border-color var(--dur-fast) ease,
    box-shadow var(--dur-fast) ease;
}

.wizard__input:focus,
.wizard__select:focus {
  border-color: var(--accent);
  box-shadow: 0 0 0 4px rgba(47, 124, 246, 0.12);
}

.wizard__switch {
  display: inline-flex;
  align-self: flex-start;
  gap: 2px;
  padding: 3px;
  border: 1px solid var(--line);
  border-radius: var(--radius-pill);
  background: rgba(255, 255, 255, 0.55);
}

.wizard__switch-item {
  height: 30px;
  padding: 0 14px;
  border-radius: var(--radius-pill);
  font-size: var(--text-xs);
  color: var(--ink-soft);
}

.wizard__switch-item.is-active {
  background: var(--bg-warm);
  color: var(--accent-strong);
  box-shadow: var(--shadow-1);
}

.wizard__drop {
  display: grid;
  height: 96px;
  place-items: center;
  border: 1px dashed var(--line-strong);
  border-radius: var(--radius-md);
  background: rgba(255, 255, 255, 0.45);
  font-size: var(--text-sm);
  color: var(--ink-soft);
  cursor: pointer;
}

.wizard__hint {
  font-size: var(--text-xs);
  color: var(--ink-faint);
}

.field-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
  padding: var(--space-2);
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: rgba(255, 255, 255, 0.6);
}

.field-row__order {
  font-family: var(--font-mono);
  font-size: 10px;
  color: var(--ink-faint);
}

.field-row__name {
  flex: 1;
  min-width: 120px;
}

.field-row__type {
  width: 116px;
}

.field-row__actions {
  display: flex;
  gap: 2px;
}

.field-row__options {
  width: 100%;
  padding-left: 22px;
}

.icon-button {
  display: grid;
  width: 30px;
  height: 30px;
  place-items: center;
  border-radius: var(--radius-sm);
  color: var(--ink-faint);
}

.icon-button svg {
  width: 15px;
  height: 15px;
}

.icon-button:hover:not(:disabled) {
  background: rgba(255, 255, 255, 0.9);
  color: var(--ink);
}

.icon-button:disabled {
  opacity: 0.3;
}

.icon-button--danger:hover:not(:disabled) {
  color: var(--danger);
}

.wizard__add {
  align-self: flex-start;
  height: 36px;
  padding: 0 14px;
  border: 1px dashed var(--line-strong);
  border-radius: var(--radius-sm);
  font-size: var(--text-xs);
  color: var(--accent);
}

.wizard__add:hover {
  background: var(--accent-soft);
}

.preview-list {
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  overflow: hidden;
}

.preview-list__row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 14px;
  border-bottom: 1px solid var(--line);
  font-size: var(--text-sm);
}

.preview-list__row:last-child {
  border-bottom: 0;
}

.preview-list__type {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-faint);
}

.summary {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  padding: var(--space-4);
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  background: rgba(255, 255, 255, 0.55);
}

.summary__row {
  display: flex;
  justify-content: space-between;
  font-size: var(--text-sm);
}

.summary__row dt {
  color: var(--ink-soft);
}

.summary__row dd {
  color: var(--ink);
}

.summary__fields {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}

.summary__chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  border: 1px solid var(--line);
  border-radius: var(--radius-pill);
  font-size: var(--text-xs);
}

.summary__chip span {
  font-family: var(--font-mono);
  font-size: 10px;
  color: var(--ink-faint);
}

.wizard__foot {
  display: flex;
  justify-content: flex-end;
  gap: var(--space-2);
  padding: var(--space-4) var(--space-6);
  border-top: 1px solid var(--line);
}

.wizard__btn {
  height: 42px;
  padding: 0 20px;
  border-radius: var(--radius-sm);
  font-size: var(--text-sm);
  font-weight: 500;
}

.wizard__btn--ghost {
  border: 1px solid var(--line-strong);
  color: var(--ink-soft);
}

.wizard__btn--primary {
  background: var(--accent);
  color: #fff;
}

.wizard__btn--primary:hover:not(:disabled) {
  background: var(--accent-strong);
}

.wizard__btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

@keyframes drawer-in {
  from {
    transform: translateX(32px);
    opacity: 0;
  }
  to {
    transform: none;
    opacity: 1;
  }
}

@media (prefers-reduced-motion: reduce) {
  .wizard {
    animation: none;
  }
}
</style>
