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

          <section class="row-attachments" data-test="row-attachments">
            <header class="row-attachments__head">
              <h3>附件</h3>
              <span v-if="canEdit && attachmentsReady" class="row-attachments__hint">
                上传后立即生效
              </span>
            </header>

            <p v-if="!attachmentsReady" class="row-attachments__tip">
              保存后可添加附件
            </p>
            <template v-else>
              <div
                v-for="group in attachmentGroups"
                :key="group.key"
                class="row-attachments__group"
              >
                <h4>{{ group.label }}</h4>
                <ul class="row-attachments__list">
                  <li
                    v-for="item in group.items"
                    :key="item.id"
                    class="row-attachments__item"
                  >
                    <span class="row-attachments__name" :title="item.filename">
                      {{ item.filename }}
                    </span>
                    <span class="row-attachments__size">{{ formatSize(item.size) }}</span>
                    <button
                      type="button"
                      class="row-attachments__action"
                      @click="$emit('attachment-download', item)"
                    >
                      下载
                    </button>
                    <button
                      v-if="canEdit"
                      type="button"
                      class="row-attachments__action row-attachments__action--danger"
                      @click="$emit('attachment-remove', item)"
                    >
                      删除
                    </button>
                  </li>
                </ul>
                <p v-if="!group.items.length" class="row-attachments__empty">
                  暂无附件
                </p>
              </div>

              <div v-if="canEdit" class="row-attachments__upload">
                <label v-if="attachmentFields.length" class="row-attachments__slot">
                  <span>附件字段</span>
                  <select v-model="uploadSlot" class="row-field__control">
                    <option value="">默认附件</option>
                    <option
                      v-for="field in attachmentFields"
                      :key="field.id"
                      :value="String(field.id)"
                    >
                      {{ field.display_name }}
                    </option>
                  </select>
                </label>
                <label class="row-attachments__pick">
                  {{ uploading ? '上传中…' : '上传附件' }}
                  <input
                    ref="uploadInput"
                    type="file"
                    class="sr-only"
                    :disabled="uploading"
                    @change="onPick"
                  />
                </label>
              </div>
            </template>
          </section>
        </div>

        <footer class="row-drawer__foot">
          <template v-if="rowSaved && row">
            <button
              type="button"
              class="row-drawer__btn row-drawer__btn--primary"
              data-action="done"
              @click="close"
            >
              完成
            </button>
          </template>
          <template v-else>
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
          </template>
        </footer>
      </aside>
    </div>
  </Teleport>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { useFocusTrap } from '../composables/useFocusTrap'
import { useUiStore } from '../store/ui'
import { DIRTY_MESSAGE, useDirtyGuard } from '../utils/dirty'

// 行编辑抽屉：必填即时校验，提交前不改动数据类型
const emit = defineEmits([
  'close', 'submit', 'attachment-upload', 'attachment-remove',
  'attachment-download',
])

const props = defineProps({
  visible: { type: Boolean, default: false },
  fields: { type: Array, default: () => [] },
  row: { type: Object, default: null },
  saving: { type: Boolean, default: false },
  attachments: { type: Object, default: () => ({}) },
  attachmentFields: { type: Array, default: () => [] },
  canEdit: { type: Boolean, default: false },
  rowSaved: { type: Boolean, default: false },
  uploading: { type: Boolean, default: false },
})

const values = reactive({})
const errors = reactive({})
const drawer = ref(null)
const uploadInput = ref(null)
const dirtyGuard = useDirtyGuard('row-drawer')
// 打开时的 values 快照，用于判断是否有未提交修改
let snapshot = ''
// 当前选择的附件槽位：'' 表示默认附件，其它值为附件字段 ID
const uploadSlot = ref('')

// 附件字段列表：用于上传时选择归属
const attachmentFields = computed(() => props.attachmentFields)

// 编辑已保存行默认视为已保存；新增行需父组件在保存成功后显式置 true
const attachmentsReady = computed(() => props.rowSaved || Boolean(props.row?.id))

/**
 * 把按槽位分组的附件整理为界面分组。
 *
 * 有附件字段时按字段名显示；没有字段或默认槽位有文件时显示“默认附件”。
 *
 * @returns {Array<{key: string, label: string, items: Array}>} 分组列表
 */
const attachmentGroups = computed(() => {
  const groups = []
  const defaultItems = props.attachments?.default || []
  if (defaultItems.length || !attachmentFields.value.length) {
    groups.push({ key: 'default', label: '默认附件', items: defaultItems })
  }
  attachmentFields.value.forEach((field) => {
    groups.push({
      key: String(field.id),
      label: field.display_name,
      items: props.attachments?.[String(field.id)] || [],
    })
  })
  return groups
})

/**
 * 把字节数格式化为可读大小。
 *
 * @param {number} size 字节数
 * @returns {string} 例如 2.0 KB
 */
function formatSize(size) {
  const value = Number(size) || 0
  if (value < 1024) return `${value} B`
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(1)} KB`
  return `${(value / 1024 / 1024).toFixed(1)} MB`
}

/**
 * 选择文件后把槽位与文件交给父组件上传。
 *
 * @param {Event} event 文件选择事件
 * @returns {void}
 */
function onPick(event) {
  const file = event.target.files?.[0]
  if (!file) return
  emit('attachment-upload', { file, fieldId: uploadSlot.value || null })
  event.target.value = ''
}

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

// 新增行保存成功后：抽屉切到“完成”态，焦点移到上传入口
watch(
  () => props.rowSaved,
  async (saved) => {
    if (!saved || !props.visible) return
    await nextTick()
    uploadInput.value?.focus()
  }
)
</script>

<style scoped>
.row-drawer__overlay {
  position: fixed;
  inset: 0;
  z-index: 120;
  display: flex;
  justify-content: flex-end;
  background: var(--overlay);
}

.row-drawer {
  display: flex;
  width: min(440px, 92vw);
  height: 100%;
  flex-direction: column;
  border-left: 1px solid var(--rule);
  background: var(--paper-raised);
  box-shadow: var(--shadow-3);
  animation: row-in var(--dur-slow) var(--ease-out);
}

.row-drawer__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: var(--space-5) var(--space-5) var(--space-3);
}

.row-drawer__head h2 {
  font-size: var(--text-lg);
  font-weight: 600;
  letter-spacing: -0.01em;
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
  background: var(--paper-sunken);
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
  border-radius: var(--radius-xs);
  background: var(--danger-soft);
  font-size: 10px;
  color: var(--danger);
}

.row-field__control {
  width: 100%;
  min-height: 44px;
  padding: 10px 14px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-sm);
  background: var(--paper-raised);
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
  box-shadow: 0 0 0 3px var(--accent-soft);
}

.row-field__error {
  font-size: 11px;
  color: var(--danger);
}

.row-attachments {
  margin-top: var(--space-4);
  padding-top: var(--space-3);
  border-top: 1px solid var(--rule);
}

.row-attachments__head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: var(--space-2);
}

.row-attachments__head h3 {
  font-family: var(--font-display);
  font-size: var(--text-md);
  font-weight: 600;
}

.row-attachments__hint,
.row-attachments__tip {
  font-size: var(--text-xs);
  color: var(--ink-faint);
}

.row-attachments__tip {
  margin-top: var(--space-2);
  padding: 10px 12px;
  border: 1px dashed var(--line-strong);
  border-radius: var(--radius-sm);
  background: var(--paper-sunken);
}

.row-attachments__group {
  margin-top: var(--space-3);
}

.row-attachments__group h4 {
  font-size: var(--text-xs);
  font-weight: 600;
  color: var(--ink-soft);
}

.row-attachments__list {
  margin-top: var(--space-1);
  list-style: none;
}

.row-attachments__item {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  min-height: 44px;
  border-bottom: 1px solid var(--line);
  font-size: var(--text-sm);
}

.row-attachments__name {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.row-attachments__size {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-faint);
}

.row-attachments__action {
  display: inline-flex;
  min-width: 44px;
  min-height: 44px;
  align-items: center;
  justify-content: center;
  font-size: var(--text-xs);
  color: var(--accent);
}

.row-attachments__action--danger {
  color: var(--danger);
}

.row-attachments__action:focus-visible,
.row-attachments__pick:focus-within,
.row-attachments__slot select:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}

.row-attachments__empty {
  margin-top: var(--space-1);
  font-size: var(--text-xs);
  color: var(--ink-faint);
}

.row-attachments__upload {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2);
  margin-top: var(--space-3);
}

.row-attachments__slot {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: var(--text-xs);
  color: var(--ink-soft);
}

.row-attachments__slot select {
  min-height: 44px;
}

.row-attachments__pick {
  display: inline-flex;
  min-height: 44px;
  align-items: center;
  padding: 0 16px;
  border: 1px dashed var(--line-strong);
  border-radius: var(--radius-sm);
  font-size: var(--text-xs);
  color: var(--accent);
  cursor: pointer;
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
  color: var(--paper-raised);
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
