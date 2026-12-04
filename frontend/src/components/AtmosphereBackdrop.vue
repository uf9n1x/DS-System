<template>
  <div
    class="atmosphere"
    :class="`atmosphere--${intensity}`"
    aria-hidden="true"
  >
    <div class="atmosphere__glow atmosphere__glow--ice" />
    <div class="atmosphere__glow atmosphere__glow--mint" />
    <div class="atmosphere__glow atmosphere__glow--warm" />
    <div class="atmosphere__grain" />
  </div>
</template>

<script setup>
// 页面氛围层：三层径向光雾 + 低透明噪点，固定在最底层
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
  background: var(--bg-base);
}

.atmosphere__glow {
  position: absolute;
  border-radius: 50%;
  filter: blur(0.5px);
  will-change: transform;
}

.atmosphere__glow--ice {
  top: -28vh;
  left: -14vw;
  width: 76vw;
  height: 76vw;
  background: radial-gradient(
    circle at center,
    rgba(74, 152, 255, 0.30),
    rgba(74, 152, 255, 0) 62%
  );
}

.atmosphere__glow--mint {
  right: -20vw;
  bottom: -32vh;
  width: 68vw;
  height: 68vw;
  background: radial-gradient(
    circle at center,
    rgba(56, 214, 196, 0.20),
    rgba(56, 214, 196, 0) 60%
  );
}

.atmosphere__glow--warm {
  top: 18vh;
  left: 34vw;
  width: 46vw;
  height: 46vw;
  background: radial-gradient(
    circle at center,
    rgba(255, 255, 255, 0.95),
    rgba(255, 255, 255, 0) 68%
  );
}

.atmosphere--vivid .atmosphere__glow--ice {
  background: radial-gradient(
    circle at center,
    rgba(74, 152, 255, 0.42),
    rgba(74, 152, 255, 0) 64%
  );
}

.atmosphere--vivid .atmosphere__glow--mint {
  background: radial-gradient(
    circle at center,
    rgba(56, 214, 196, 0.28),
    rgba(56, 214, 196, 0) 62%
  );
}

.atmosphere__grain {
  position: absolute;
  inset: 0;
  opacity: 0.035;
  mix-blend-mode: overlay;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='160' height='160'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='2'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
}

@media (prefers-reduced-motion: no-preference) {
  .atmosphere__glow--ice {
    animation: drift-ice 26s ease-in-out infinite alternate;
  }
  .atmosphere__glow--mint {
    animation: drift-mint 32s ease-in-out infinite alternate;
  }
}

@keyframes drift-ice {
  from {
    transform: translate3d(0, 0, 0) scale(1);
  }
  to {
    transform: translate3d(3vw, 2vh, 0) scale(1.06);
  }
}

@keyframes drift-mint {
  from {
    transform: translate3d(0, 0, 0) scale(1.02);
  }
  to {
    transform: translate3d(-2vw, -3vh, 0) scale(1);
  }
}
</style>
