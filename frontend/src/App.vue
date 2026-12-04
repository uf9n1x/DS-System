<template>
  <AtmosphereBackdrop />
  <div class="app-content">
    <router-view />
  </div>
  <AppToaster />
  <ConfirmDialog />
  <PromptDialog />
</template>

<script setup>
import AtmosphereBackdrop from './components/AtmosphereBackdrop.vue'
import AppToaster from './components/AppToaster.vue'
import ConfirmDialog from './components/ConfirmDialog.vue'
import PromptDialog from './components/PromptDialog.vue'

// 根组件承载路由与全局反馈层
</script>

<style scoped>
.app-content {
  position: relative;
  z-index: 1;
}
</style>
