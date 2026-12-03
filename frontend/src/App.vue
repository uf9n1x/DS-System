<template>
  <router-view />
  <AppToaster />
  <ConfirmDialog />
  <PromptDialog />
</template>

<script setup>
import AppToaster from './components/AppToaster.vue'
import ConfirmDialog from './components/ConfirmDialog.vue'
import PromptDialog from './components/PromptDialog.vue'

// 根组件承载路由与全局反馈层
</script>
