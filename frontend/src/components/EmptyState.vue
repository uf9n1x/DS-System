<template>
  <div class="flex flex-col items-center justify-center py-16 text-slate-400">
    <svg class="w-12 h-12 mb-3" fill="none" stroke="currentColor" viewBox="0 0 24 24">
      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5"
        d="M3 7a2 2 0 012-2h4l2 2h8a2 2 0 012 2v9a2 2 0 01-2 2H5a2 2 0 01-2-2V7z" />
    </svg>
    <p class="text-sm">{{ text }}</p>
    <slot />
  </div>
</template>

<script setup>
// 通用空状态占位
defineProps({ text: { type: String, default: '暂无内容' } })
</script>
