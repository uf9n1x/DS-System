<template>
  <svg
    class="node-type-icon"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    :width="size"
    :height="size"
    aria-hidden="true"
  >
    <template v-if="icon === 'folder'">
      <path
        stroke-linecap="round"
        stroke-linejoin="round"
        stroke-width="1.7"
        d="M3.5 7.5a2 2 0 0 1 2-2h3.6l1.8 2h7.6a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z"
      />
    </template>
    <template v-else-if="icon === 'table'">
      <rect x="3.5" y="4.5" width="17" height="15" rx="2" stroke-width="1.7" />
      <path stroke-linecap="round" stroke-width="1.7" d="M3.5 9.5h17M9 9.5v10M15 9.5v10" />
    </template>
    <template v-else-if="icon === 'grid'">
      <rect x="3.5" y="4.5" width="17" height="15" rx="2" stroke-width="1.7" />
      <path stroke-linecap="round" stroke-width="1.7" d="M3.5 9.5h17M3.5 14.5h17M9 4.5v15M15 4.5v15" />
    </template>
    <template v-else-if="icon === 'image'">
      <rect x="3.5" y="4.5" width="17" height="15" rx="2" stroke-width="1.7" />
      <circle cx="9" cy="9.5" r="1.5" stroke-width="1.5" />
      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.7"
        d="m5.5 17 4.2-4.2 3.1 3.1 2.2-2.2 3.5 3.3" />
    </template>
    <template v-else-if="icon === 'presentation'">
      <rect x="3.5" y="4.5" width="17" height="12" rx="2" stroke-width="1.7" />
      <path stroke-linecap="round" stroke-width="1.7" d="M12 16.5v3M8.5 21h7" />
    </template>
    <template v-else-if="icon === 'archive'">
      <rect x="3.5" y="4.5" width="17" height="5" rx="1.5" stroke-width="1.7" />
      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.7"
        d="M5 9.5v8a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-8M10 13.5h4" />
    </template>
    <template v-else>
      <path
        stroke-linecap="round"
        stroke-linejoin="round"
        stroke-width="1.7"
        d="M6.5 3.5h7l4 4v13h-11zM13.5 3.5v4h4M9 12h6M9 15.5h6"
      />
    </template>
  </svg>
</template>

<script setup>
// 节点类型图标：形状编码，颜色由父级 currentColor 控制
defineProps({
  icon: { type: String, default: 'document' },
  size: { type: [Number, String], default: 16 },
})
</script>
