<template>
  <nav class="flex min-w-0 items-center gap-1.5 text-xs text-[var(--ink-soft)]" aria-label="当前位置">
    <template v-for="(item, index) in items" :key="`${item.id}-${index}`">
      <span v-if="index > 0" class="font-mono text-[11px] text-[var(--ink-faint)]">/</span>
      <router-link
        v-if="item.to && index < items.length - 1"
        :to="item.to"
        class="max-w-[12rem] truncate rounded-[3px] px-1 py-0.5 transition-colors hover:text-[var(--accent)]"
      >
        {{ item.name }}
      </router-link>
      <span
        v-else
        class="max-w-[16rem] truncate px-1 py-0.5 font-display font-semibold text-[var(--ink)]"
        aria-current="page"
      >
        {{ item.name }}
      </span>
    </template>
  </nav>
</template>

<script setup>
// 面包屑：移动端只保留最后两级
defineProps({
  items: { type: Array, default: () => [] },
})
</script>
