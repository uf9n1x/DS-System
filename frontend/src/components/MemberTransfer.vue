<template>
  <Teleport to="body">
    <div v-if="visible" class="transfer-overlay" @click.self="close" @keydown.esc="close">
      <section
        ref="dialog"
        class="transfer"
        role="dialog"
        aria-modal="true"
        aria-label="管理成员"
        tabindex="-1"
      >
        <header class="transfer__head">
          <h2>管理成员</h2>
          <button type="button" class="transfer__close" aria-label="关闭" @click="close">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
              <path d="M6 6l12 12M18 6L6 18" />
            </svg>
          </button>
        </header>

        <div class="transfer__body">
          <div class="transfer__column" data-list="available">
            <p class="transfer__label">可选</p>
            <button
              v-for="user in available"
              :key="user.id"
              type="button"
              class="transfer__user"
              :data-user="user.id"
              @click="add(user.id)"
            >
              {{ user.username }}
              <span aria-hidden="true">+</span>
            </button>
            <p v-if="!available.length" class="transfer__empty">已全部加入</p>
          </div>

          <div class="transfer__column transfer__column--selected" data-list="selected">
            <p class="transfer__label">已选</p>
            <button
              v-for="user in selected"
              :key="user.id"
              type="button"
              class="transfer__user"
              :data-user="user.id"
              @click="remove(user.id)"
            >
              {{ user.username }}
              <span aria-hidden="true">−</span>
            </button>
            <p v-if="!selected.length" class="transfer__empty">暂无成员</p>
          </div>
        </div>

        <footer class="transfer__foot">
          <button type="button" class="transfer__btn transfer__btn--ghost" @click="close">取消</button>
          <button type="button" class="transfer__btn transfer__btn--primary" @click="save">保存</button>
        </footer>
      </section>
    </div>
  </Teleport>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { useFocusTrap } from '../composables/useFocusTrap'

// 双栏成员穿梭框：点击即移动，保存时回传完整 ID 列表
const props = defineProps({
  visible: { type: Boolean, default: false },
  users: { type: Array, default: () => [] },
  modelValue: { type: Array, default: () => [] },
})
const emit = defineEmits(['close', 'save', 'update:modelValue'])

const current = ref([])
const dialog = ref(null)

// 焦点陷阱：ESC 关闭并归还焦点
useFocusTrap(dialog, computed(() => props.visible), close)

// 打开时同步当前成员
watch(
  () => [props.visible, props.modelValue],
  () => {
    if (props.visible) current.value = [...props.modelValue]
  },
  { immediate: true, deep: true }
)

const selected = computed(() =>
  props.users.filter((user) => current.value.includes(user.id))
)
const available = computed(() =>
  props.users.filter((user) => !current.value.includes(user.id))
)

// 加入成员
function add(userId) {
  current.value = [...current.value, userId]
  emit('update:modelValue', current.value)
}

// 移除成员
function remove(userId) {
  current.value = current.value.filter((id) => id !== userId)
  emit('update:modelValue', current.value)
}

// 保存并关闭
function save() {
  emit('save', current.value)
  close()
}

// 关闭
function close() {
  emit('close')
}
</script>

<style scoped>
.transfer-overlay {
  position: fixed;
  inset: 0;
  z-index: 120;
  display: grid;
  place-items: center;
  padding: var(--space-4);
  background: var(--overlay);
}

.transfer {
  display: flex;
  width: min(560px, 100%);
  max-height: calc(100vh - 48px);
  flex-direction: column;
  padding: var(--space-5);
  border: 1px solid var(--rule);
  border-radius: var(--radius-lg);
  background: var(--paper-raised);
  box-shadow: var(--shadow-3);
}

.transfer__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.transfer__head h2 {
  font-family: var(--font-display);
  font-size: var(--text-lg);
  font-weight: 600;
}

.transfer__close {
  display: grid;
  width: 32px;
  height: 32px;
  place-items: center;
  border-radius: var(--radius-sm);
  color: var(--ink-soft);
}

.transfer__close:hover {
  background: var(--paper-sunken);
}

.transfer__close svg {
  width: 16px;
  height: 16px;
}

.transfer__body {
  display: grid;
  min-height: 0;
  flex: 1;
  grid-template-columns: 1fr 1fr;
  gap: var(--space-3);
  margin-top: var(--space-4);
  overflow-y: auto;
}

.transfer__column {
  display: flex;
  min-height: 200px;
  flex-direction: column;
  gap: 2px;
  padding: var(--space-2);
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: var(--paper-sunken);
}

.transfer__column--selected {
  background: var(--accent-soft);
}

.transfer__label {
  padding: 4px 8px;
  font-size: 10px;
  letter-spacing: 0.08em;
  color: var(--ink-faint);
}

.transfer__user {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 7px 8px;
  border-radius: var(--radius-sm);
  font-size: var(--text-sm);
  color: var(--ink);
  text-align: left;
}

.transfer__user:hover {
  background: var(--paper-raised);
}

.transfer__user span {
  font-family: var(--font-mono);
  color: var(--ink-faint);
}

.transfer__empty {
  padding: 8px;
  font-size: var(--text-xs);
  color: var(--ink-faint);
}

.transfer__foot {
  display: flex;
  flex-shrink: 0;
  justify-content: flex-end;
  gap: var(--space-2);
  margin-top: var(--space-4);
}

.transfer__btn {
  height: 38px;
  padding: 0 16px;
  border-radius: var(--radius-sm);
  font-size: var(--text-sm);
}

.transfer__btn--ghost {
  border: 1px solid var(--line-strong);
  color: var(--ink-soft);
}

.transfer__btn--primary {
  background: var(--accent);
  color: var(--paper-raised);
}
</style>
