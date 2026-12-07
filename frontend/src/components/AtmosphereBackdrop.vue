<template>
  <div
    class="atmosphere"
    :class="`atmosphere--${intensity}`"
    aria-hidden="true"
  >
    <div class="atmosphere__warmth" />
    <div class="atmosphere__grain" />
    <div class="atmosphere__rule" />
  </div>
</template>

<script setup>
// 页面氛围层：暖纸底 + 左上极淡朱砂径向 + 噪点，固定在最底层
defineProps({
  intensity: {
    type: String,
    default: 'subtle',
    validator: (value) => ['subtle', 'vivid'].includes(value),
  },
})
</script>

<style scoped>
.atmosphere {
  position: fixed;
  inset: 0;
  z-index: 0;
  overflow: hidden;
  pointer-events: none;
  background: var(--paper);
}

.atmosphere__warmth {
  position: absolute;
  inset: 0;
  background: radial-gradient(
    1100px 720px at 12% -8%,
    rgba(156, 59, 46, 0.05),
    rgba(156, 59, 46, 0) 68%
  );
}

.atmosphere__rule {
  position: absolute;
  top: 0;
  right: 0;
  left: 0;
  height: 1px;
  background: var(--rule);
}

.atmosphere__grain {
  position: absolute;
  inset: 0;
  opacity: 0.025;
  mix-blend-mode: multiply;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='160' height='160'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='2'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
}
</style>
