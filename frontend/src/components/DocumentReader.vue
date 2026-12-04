<template>
  <section class="reader">
    <header class="reader__head">
      <span class="reader__file">{{ version?.filename || '—' }}</span>
      <button
        v-if="document?.can_edit_text"
        type="button"
        class="reader__edit"
        data-action="edit"
        @click="editing ? cancel() : startEdit()"
      >
        {{ editing ? '取消' : '编辑' }}
      </button>
    </header>

    <div v-if="isImage" class="reader__media">
      <img :src="previewUrl" alt="预览" />
    </div>
    <div v-else-if="isFrame" class="reader__media">
      <iframe :src="previewUrl" :title="version?.filename || '预览'" />
    </div>
    <div v-else-if="document?.can_edit_text" class="reader__text">
      <textarea
        v-if="editing"
        v-model="draft"
        class="reader__textarea"
        aria-label="正文"
      />
      <pre v-else class="reader__prose">{{ modelValue || '—' }}</pre>
    </div>
    <EmptyState v-else text="该类型不支持在线预览">
      <a class="reader__download" :href="downloadUrl" target="_blank" rel="noopener">下载</a>
    </EmptyState>

    <footer v-if="editing" class="reader__foot">
      <span class="reader__count">{{ draft.length }} 字</span>
      <button type="button" class="reader__save" data-action="save" @click="save">保存</button>
    </footer>
  </section>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import EmptyState from './EmptyState.vue'

// 文档阅读器：图片、PDF/DOCX 内嵌预览与 txt/md 阅读编辑切换
const props = defineProps({
  document: { type: Object, default: null },
  version: { type: Object, default: null },
  modelValue: { type: String, default: '' },
  previewUrl: { type: String, default: '' },
  downloadUrl: { type: String, default: '' },
})
const emit = defineEmits(['update:modelValue', 'save'])

const editing = ref(false)
const draft = ref('')

const isImage = computed(() => /\.(jpe?g|png)$/i.test(props.version?.filename || ''))
const isFrame = computed(() => /\.(pdf|docx)$/i.test(props.version?.filename || ''))

// 切换版本时退出编辑并同步正文
watch(
  () => [props.version?.id, props.modelValue],
  () => {
    editing.value = false
    draft.value = props.modelValue
  },
  { immediate: true }
)

// 进入编辑
function startEdit() {
  draft.value = props.modelValue
  editing.value = true
}

// 放弃修改
function cancel() {
  draft.value = props.modelValue
  editing.value = false
}

// 保存正文
function save() {
  emit('update:modelValue', draft.value)
  emit('save', draft.value)
}
</script>

<style scoped>
.reader {
  display: flex;
  flex-direction: column;
  min-height: 520px;
  border: 1px solid var(--glass-border);
  border-radius: var(--radius-lg);
  background: rgba(255, 255, 255, 0.72);
  overflow: hidden;
}

.reader__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px var(--space-5);
  border-bottom: 1px solid var(--line);
}

.reader__file {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-faint);
}

.reader__edit {
  height: 30px;
  padding: 0 12px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-sm);
  font-size: var(--text-xs);
  color: var(--ink-soft);
}

.reader__edit:hover {
  color: var(--accent);
  border-color: var(--accent);
}

.reader__media {
  display: grid;
  flex: 1;
  place-items: center;
  padding: var(--space-4);
  background: rgba(242, 248, 255, 0.6);
}

.reader__media img {
  max-height: 68vh;
  max-width: 100%;
  border-radius: var(--radius-sm);
}

.reader__media iframe {
  width: 100%;
  height: 68vh;
  border: 0;
  border-radius: var(--radius-sm);
  background: #fff;
}

.reader__text {
  flex: 1;
  overflow-y: auto;
}

.reader__prose {
  max-width: 78ch;
  margin: 0 auto;
  padding: var(--space-6) var(--space-5);
  font-family: var(--font-body);
  font-size: var(--text-base);
  line-height: 1.8;
  color: var(--ink);
  white-space: pre-wrap;
  word-break: break-word;
}

.reader__textarea {
  display: block;
  width: 100%;
  min-height: 60vh;
  padding: var(--space-5);
  border: 0;
  background: transparent;
  font-family: var(--font-mono);
  font-size: var(--text-sm);
  line-height: 1.8;
  color: var(--ink);
  outline: none;
  resize: vertical;
}

.reader__foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px var(--space-5);
  border-top: 1px solid var(--line);
  background: rgba(255, 255, 255, 0.6);
}

.reader__count {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-faint);
}

.reader__save {
  height: 36px;
  padding: 0 18px;
  border-radius: var(--radius-sm);
  background: var(--accent);
  color: #fff;
  font-size: var(--text-sm);
  font-weight: 500;
}

.reader__save:hover {
  background: var(--accent-strong);
}

.reader__download {
  display: inline-flex;
  height: 36px;
  align-items: center;
  padding: 0 16px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-sm);
  font-size: var(--text-xs);
  color: var(--ink-soft);
}
</style>
