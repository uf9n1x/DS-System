<template>
  <div v-if="visible" class="fixed inset-0 z-50 flex items-center justify-center bg-black/30">
    <div class="w-[420px] rounded-lg bg-white p-5 shadow-xl">
      <h3 class="text-base font-semibold text-slate-800">记录已被修改</h3>
      <p class="mt-2 text-sm text-slate-600">{{ message }}</p>
      <div class="mt-5 flex justify-end gap-2">
        <button class="btn-secondary" @click="$emit('reload')">重新加载</button>
        <button class="btn-danger" @click="$emit('overwrite')">覆盖</button>
      </div>
    </div>
  </div>
</template>

<script setup>
// 乐观锁冲突弹窗：覆盖或重新加载
defineProps({
  visible: { type: Boolean, default: false },
  message: { type: String, default: '' },
})
defineEmits(['overwrite', 'reload'])
</script>

<style scoped>
.btn-secondary {
  padding: 6px 14px;
  border-radius: 6px;
  border: 1px solid #e2e8f0;
  font-size: 13px;
}
.btn-danger {
  padding: 6px 14px;
  border-radius: 6px;
  background: #dc2626;
  color: #fff;
  font-size: 13px;
}
</style>
