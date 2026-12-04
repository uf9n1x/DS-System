<template>
  <div class="relative flex min-h-screen items-stretch">
    <section
      class="relative hidden w-[54%] flex-col justify-between px-14 py-12 lg:flex xl:px-20"
      aria-hidden="true"
    >
      <div class="flex items-center gap-3">
        <span
          class="grid h-10 w-10 place-items-center rounded-xl bg-gradient-to-br from-[var(--accent)] to-[#5aa2ff] text-sm font-bold text-white shadow-[0_10px_24px_rgba(47,124,246,0.35)]"
        >
          DS
        </span>
        <span class="font-display text-lg font-semibold tracking-[-0.03em] text-[var(--ink)]">
          DS 资料库
        </span>
      </div>

      <div class="max-w-[30rem]">
        <p class="font-mono text-[11px] font-medium tracking-[0.24em] text-[var(--accent)]">
          DS-SYSTEM
        </p>
        <h1 class="mt-5 font-display text-[clamp(2.75rem,4.4vw,4.25rem)] font-bold leading-[1.02] tracking-[-0.04em] text-[var(--ink)]">
          内网资料<br />统一归档
        </h1>
        <div class="mt-8 h-px w-24 bg-gradient-to-r from-[var(--edge)] to-transparent" />
      </div>

      <div class="flex items-end gap-10 font-mono text-[11px] tracking-[0.14em] text-[var(--ink-faint)]">
        <span>DS-SYSTEM</span>
        <span>PRIVATE / LAN</span>
      </div>
    </section>

    <section class="flex flex-1 items-center justify-center px-5 py-10 sm:px-8">
      <div class="w-full max-w-[420px]">
        <div class="mb-8 flex items-center gap-3 lg:hidden">
          <span
            class="grid h-9 w-9 place-items-center rounded-lg bg-gradient-to-br from-[var(--accent)] to-[#5aa2ff] text-xs font-bold text-white"
          >
            DS
          </span>
          <span class="font-display text-base font-semibold tracking-[-0.02em]">DS 资料库</span>
        </div>
        <div class="glass-panel p-7 sm:p-9">
          <slot />
        </div>
      </div>
    </section>
  </div>
</template>

<script setup>
// 认证页外壳：左侧品牌构图 + 右侧玻璃表单，窄屏只保留表单
</script>
