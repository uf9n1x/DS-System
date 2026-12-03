import { defineStore } from 'pinia'

let toastSeed = 0

// 全局交互反馈：toast、确认弹层与输入弹层
export const useUiStore = defineStore('ui', {
  state: () => ({
    toasts: [],
    confirmState: null,
    promptState: null,
  }),
  actions: {
    // 显示一条 toast，返回其 ID
    toast(message, type = 'info', duration = 3200) {
      if (!message) return null
      const id = ++toastSeed
      this.toasts.push({ id, message: String(message), type })
      if (duration > 0) {
        setTimeout(() => this.dismissToast(id), duration)
      }
      return id
    },
    // 关闭指定 toast
    dismissToast(id) {
      this.toasts = this.toasts.filter((item) => item.id !== id)
    },
    // 打开确认弹层，返回 Promise<boolean>
    confirm(options = {}) {
      return new Promise((resolve) => {
        this.confirmState = {
          title: options.title || '请确认',
          message: options.message || '',
          confirmText: options.confirmText || '确定',
          cancelText: options.cancelText || '取消',
          danger: Boolean(options.danger),
          resolve,
        }
      })
    },
    // 关闭确认弹层并回传结果
    resolveConfirm(value) {
      const state = this.confirmState
      this.confirmState = null
      if (state) state.resolve(Boolean(value))
    },
    // 打开输入弹层，返回 Promise<string|null>
    prompt(options = {}) {
      return new Promise((resolve) => {
        this.promptState = {
          title: options.title || '请输入',
          label: options.label || '',
          defaultValue: options.defaultValue ?? '',
          placeholder: options.placeholder || '',
          confirmText: options.confirmText || '确定',
          cancelText: options.cancelText || '取消',
          resolve,
        }
      })
    },
    // 关闭输入弹层并回传结果
    resolvePrompt(value) {
      const state = this.promptState
      this.promptState = null
      if (state) state.resolve(value)
    },
  },
})
