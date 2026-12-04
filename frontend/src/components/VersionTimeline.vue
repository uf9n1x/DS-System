<template>
  <aside class="timeline" aria-label="版本时间线">
    <h2 class="timeline__title">版本</h2>
    <ol class="timeline__list">
      <li
        v-for="version in versions"
        :key="version.id"
        class="timeline__item"
        :class="{
          'is-current': version.id === currentId,
          'is-selected': version.id === selectedId,
        }"
      >
        <button type="button" class="timeline__main" @click="$emit('select', version.id)">
          <span class="timeline__dot" aria-hidden="true" />
          <span class="timeline__body">
            <span class="timeline__line">
              <span class="timeline__no">v{{ version.version_no }}</span>
              <span v-if="version.id === currentId" class="timeline__tag">当前</span>
              <span class="timeline__status" :class="`is-${version.extract_status}`">
                {{ statusLabel(version.extract_status) }}
              </span>
            </span>
            <span class="timeline__meta">
              {{ formatTime(version.created_at) }} · {{ formatSize(version.size) }}
            </span>
          </span>
        </button>
        <button
          v-if="canManage && version.id !== currentId"
          type="button"
          class="timeline__rollback"
          data-action="rollback"
          @click="$emit('rollback', version)"
        >
          回滚
        </button>
        <button
          type="button"
          class="timeline__download"
          data-action="download"
          @click="$emit('download', version)"
        >
          下载
        </button>
      </li>
    </ol>
  </aside>
</template>

<script setup>
// 版本时间线：当前版本高亮，历史按时间倒序
defineProps({
  versions: { type: Array, default: () => [] },
  currentId: { type: Number, default: null },
  selectedId: { type: Number, default: null },
  canManage: { type: Boolean, default: false },
})
defineEmits(['select', 'rollback', 'download'])

// 抽取状态文案
function statusLabel(status) {
  return {
    ok: '已索引',
    failed: '索引失败',
    pending: '索引中',
  }[status] || '—'
}

// 时间显示到分钟
function formatTime(value) {
  return value ? value.slice(0, 16).replace('T', ' ') : '—'
}

// 文件大小
function formatSize(size) {
  if (size === null || size === undefined) return '—'
  if (size < 1024) return `${size} B`
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`
  return `${(size / 1024 / 1024).toFixed(1)} MB`
}
</script>

<style scoped>
.timeline {
  padding: var(--space-4);
  border: 1px solid var(--line);
  border-radius: var(--radius-lg);
  background: rgba(255, 255, 255, 0.55);
}

.timeline__title {
  font-size: var(--text-xs);
  font-weight: 500;
  letter-spacing: 0.08em;
  color: var(--ink-faint);
}

.timeline__list {
  display: flex;
  flex-direction: column;
  gap: 2px;
  margin-top: var(--space-3);
  list-style: none;
}

.timeline__item {
  position: relative;
  display: flex;
  align-items: center;
  gap: var(--space-2);
  border-radius: var(--radius-sm);
  transition: background-color var(--dur-fast) ease;
}

.timeline__item:hover {
  background: rgba(255, 255, 255, 0.75);
}

.timeline__item.is-selected {
  background: rgba(47, 124, 246, 0.06);
}

.timeline__main {
  display: flex;
  flex: 1;
  align-items: flex-start;
  gap: 10px;
  min-width: 0;
  padding: 10px 8px;
  text-align: left;
}

.timeline__dot {
  width: 7px;
  height: 7px;
  margin-top: 6px;
  border-radius: 50%;
  background: var(--line-strong);
}

.timeline__item.is-current .timeline__dot {
  background: var(--accent);
  box-shadow: 0 0 0 3px rgba(47, 124, 246, 0.16);
}

.timeline__body {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.timeline__line {
  display: flex;
  align-items: center;
  gap: 6px;
}

.timeline__no {
  font-family: var(--font-mono);
  font-size: var(--text-sm);
  color: var(--ink);
}

.timeline__tag {
  padding: 1px 6px;
  border-radius: var(--radius-pill);
  background: var(--accent-soft);
  font-size: 10px;
  color: var(--accent-strong);
}

.timeline__status {
  font-size: 10px;
  color: var(--ink-faint);
}

.timeline__status.is-failed {
  color: #b45309;
}

.timeline__meta {
  font-family: var(--font-mono);
  font-size: 10px;
  color: var(--ink-faint);
}

.timeline__rollback {
  padding: 4px 8px;
  font-size: 10px;
  color: var(--accent);
  opacity: 0;
  transition: opacity var(--dur-fast) ease;
}

.timeline__download {
  padding: 4px 8px;
  font-size: 10px;
  color: var(--ink-soft);
}

.timeline__download:hover {
  color: var(--accent);
}

.timeline__item:hover .timeline__rollback,
.timeline__rollback:focus-visible {
  opacity: 1;
}
</style>
