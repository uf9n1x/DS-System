<template>
  <div class="auth-shell">
    <section class="auth-brand" aria-hidden="true">
      <div class="auth-brand__mark">
        <span class="auth-brand__box">DS</span>
        <span class="auth-brand__name">DS 资料库</span>
      </div>

      <div class="auth-brand__copy">
        <p class="auth-brand__eyebrow">DS-SYSTEM / PRIVATE ARCHIVE</p>
        <h1 class="auth-brand__title">内网资料<br />统一归档</h1>
        <div class="auth-brand__rule" />
      </div>

      <div class="auth-brand__foot">
        <span>DS-SYSTEM</span>
        <span>PRIVATE / LAN</span>
      </div>
    </section>

    <section class="auth-form">
      <div class="auth-form__inner">
        <div class="auth-form__mobile-brand">
          <span class="auth-brand__box">DS</span>
          <span class="auth-brand__name">DS 资料库</span>
        </div>
        <div class="auth-panel">
          <slot />
        </div>
      </div>
    </section>
  </div>
</template>

<script setup>
// 认证页外壳：左侧档案品牌构图 + 右侧纸面表单，窄屏只保留表单
</script>

<style scoped>
.auth-shell {
  display: flex;
  min-height: 100vh;
  align-items: stretch;
}

.auth-brand {
  display: none;
  width: 54%;
  flex-direction: column;
  justify-content: space-between;
  padding: 48px 56px;
  border-right: 1px solid var(--rule);
}

.auth-brand__mark,
.auth-form__mobile-brand {
  display: flex;
  align-items: center;
  gap: 12px;
}

.auth-brand__box {
  display: grid;
  width: 40px;
  height: 40px;
  place-items: center;
  border: 1.5px solid var(--ink);
  border-radius: var(--radius-xs);
  background: var(--paper-raised);
  font-family: var(--font-serif);
  font-size: 16px;
  font-weight: 700;
  line-height: 1;
  color: var(--ink);
}

.auth-brand__name {
  font-family: var(--font-display);
  font-size: var(--text-lg);
  font-weight: 600;
  letter-spacing: -0.01em;
  color: var(--ink);
}

.auth-brand__copy {
  max-width: 36rem;
}

.auth-brand__eyebrow {
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 500;
  letter-spacing: 0.24em;
  color: var(--accent);
}

.auth-brand__title {
  margin-top: 20px;
  font-family: var(--font-display);
  font-size: clamp(44px, 4.4vw, 60px);
  font-weight: 600;
  line-height: 1.08;
  letter-spacing: -0.01em;
  color: var(--ink);
}

.auth-brand__rule {
  width: 56px;
  height: 1px;
  margin-top: 32px;
  background: var(--accent);
}

.auth-brand__foot {
  display: flex;
  gap: 40px;
  font-family: var(--font-mono);
  font-size: 10px;
  letter-spacing: 0.14em;
  color: var(--ink-faint);
}

.auth-form {
  display: flex;
  flex: 1;
  align-items: center;
  justify-content: center;
  padding: 40px 20px;
}

.auth-form__inner {
  width: 100%;
  max-width: 420px;
}

.auth-form__mobile-brand {
  margin-bottom: 28px;
}

.auth-panel {
  padding: 32px;
  border: 1px solid var(--rule);
  border-radius: var(--radius-sm);
  background: var(--paper-raised);
}

@media (min-width: 1024px) {
  .auth-brand {
    display: flex;
  }

  .auth-form__mobile-brand {
    display: none;
  }

  .auth-form {
    padding: 48px;
  }

  .auth-panel {
    padding: 36px;
  }
}

@media (max-width: 480px) {
  .auth-panel {
    padding: 24px 20px;
  }
}
</style>
