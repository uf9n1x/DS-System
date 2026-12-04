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
import { onBeforeUnmount } from 'vue'
import AtmosphereBackdrop from './components/AtmosphereBackdrop.vue'
import AppToaster from './components/AppToaster.vue'
import ConfirmDialog from './components/ConfirmDialog.vue'
import PromptDialog from './components/PromptDialog.vue'
import { startSessionWatch } from './composables/useSessionWatch'

// 根组件承载路由与全局反馈层
const stopSessionWatch = startSessionWatch()
onBeforeUnmount(stopSessionWatch)
</script>

<style scoped>
.app-content {
  position: relative;
  z-index: 1;
}
</style>
