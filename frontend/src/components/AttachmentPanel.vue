<template>
  <div v-if="visible" class="attachment-overlay" @click.self="$emit('close')">
    <div
      ref="dialog"
      class="attachment-panel"
      role="dialog"
      aria-modal="true"
      aria-label="附件"
      tabindex="-1"
    >
      <header class="attachment-panel__head">
        <h2>{{ title }}</h2>
        <button
          type="button"
          class="attachment-panel__close"
          aria-label="关闭"
          data-autofocus
          @click="$emit('close')"
        >
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
            <path d="M6 6l12 12M18 6L6 18" />
          </svg>
        </button>
      </header>
      <p v-if="items.length" class="attachment-panel__summary">
        共 {{ items.length }} 个，合计 {{ totalSize }}
      </p>
      <div class="attachment-panel__list">
        <div v-for="item in items" :key="item.id" class="attachment-panel__item">
          <img
            v-if="thumbnails[item.id]"
            class="attachment-panel__thumb"
            :src="thumbnails[item.id]"
            :alt="`${item.filename} 缩略图`"
          />
          <span class="attachment-panel__name">{{ item.filename }}</span>
          <span class="attachment-panel__size">{{ Math.round(item.size / 1024) }} KB</span>
          <button type="button" class="attachment-panel__download" @click="$emit('download', item)">
            下载
          </button>
          <button
            v-if="canEdit"
            type="button"
            class="attachment-panel__remove"
            @click="$emit('remove', item)"
          >
            删除
          </button>
        </div>
        <p v-if="!items.length" class="attachment-panel__empty">
          暂无附件，点击下方上传
        </p>
      </div>
      <label v-if="canEdit" class="attachment-panel__upload">
        {{ uploading ? '上传中…' : '上传附件' }}
        <input type="file" class="sr-only" @change="$emit('upload', $event)" />
      </label>
    </div>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useFocusTrap } from '../composables/useFocusTrap'

// 附件面板：只读用户只保留下载，编辑用户才渲染上传与删除
const props = defineProps({
  visible: { type: Boolean, default: false },
  items: { type: Array, default: () => [] },
  canEdit: { type: Boolean, default: false },
  // 面板标题后缀：字段名或“默认”
  slotLabel: { type: String, default: '' },
  // 附件 ID 到缩略图 object URL 的映射
  thumbnails: { type: Object, default: () => ({}) },
  uploading: { type: Boolean, default: false },
})
const emit = defineEmits(['close', 'download', 'remove', 'upload'])
const dialog = ref(null)

// 标题：有槽位名时显示“附件 · 槽位”，否则只显示“附件”
const title = computed(() => (
  props.slotLabel ? `附件 · ${props.slotLabel}` : '附件'
))

// 合计大小：按 B/KB/MB 自适应
const totalSize = computed(() => {
  const total = props.items.reduce((sum, item) => sum + (Number(item.size) || 0), 0)
  if (total < 1024) return `${total} B`
  if (total < 1024 * 1024) return `${(total / 1024).toFixed(1)} KB`
  return `${(total / 1024 / 1024).toFixed(1)} MB`
})

useFocusTrap(
  dialog,
  computed(() => props.visible),
  () => emit('close'),
)
</script>

<style scoped>
.attachment-overlay {
  position: fixed;
  inset: 0;
  z-index: 110;
  display: grid;
  place-items: center;
  padding: var(--space-4);
  background: var(--overlay);
}

.attachment-panel {
  width: min(440px, 100%);
  padding: var(--space-5);
  border: 1px solid var(--rule);
  border-radius: var(--radius-lg);
  background: var(--paper-raised);
  box-shadow: var(--shadow-3);
}

.attachment-panel__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.attachment-panel__head h2 {
  font-family: var(--font-display);
  font-size: var(--text-lg);
  font-weight: 600;
}

.attachment-panel__close {
  display: grid;
  width: 32px;
  height: 32px;
  place-items: center;
  border-radius: var(--radius-sm);
  color: var(--ink-soft);
}

.attachment-panel__close:hover {
  background: var(--paper-sunken);
}

.attachment-panel__close svg {
  width: 16px;
  height: 16px;
}

.attachment-panel__list {
  margin-top: var(--space-3);
}

.attachment-panel__summary {
  margin-top: var(--space-2);
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-faint);
}

.attachment-panel__item {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  min-height: 44px;
  padding: 6px 0;
  border-bottom: 1px solid var(--line);
  font-size: var(--text-sm);
}

.attachment-panel__thumb {
  width: 40px;
  height: 40px;
  flex: none;
  border: 1px solid var(--line);
  border-radius: var(--radius-xs);
  object-fit: cover;
  background: var(--paper-sunken);
}

.attachment-panel__name {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.attachment-panel__size {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-faint);
}

.attachment-panel__remove {
  display: inline-flex;
  min-width: 44px;
  min-height: 44px;
  align-items: center;
  justify-content: center;
  font-size: var(--text-xs);
  color: var(--danger);
}

.attachment-panel__download {
  display: inline-flex;
  min-width: 44px;
  min-height: 44px;
  align-items: center;
  justify-content: center;
  font-size: var(--text-xs);
  color: var(--accent);
}

.attachment-panel__empty {
  padding: var(--space-4) 0;
  font-size: var(--text-sm);
  color: var(--ink-faint);
}

.attachment-panel__upload {
  display: inline-flex;
  min-height: 44px;
  align-items: center;
  margin-top: var(--space-4);
  padding: 0 14px;
  border: 1px dashed var(--line-strong);
  border-radius: var(--radius-sm);
  font-size: var(--text-xs);
  color: var(--accent);
  cursor: pointer;
}

.attachment-panel__upload:focus-within,
.attachment-panel__download:focus-visible,
.attachment-panel__remove:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}
</style>
