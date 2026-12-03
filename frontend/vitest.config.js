import { defineConfig } from 'vitest/config'
import vue from '@vitejs/plugin-vue'

// 单元测试只扫 tests 目录，避免误加载 Playwright 用例
export default defineConfig({
  plugins: [vue()],
  test: {
    include: ['tests/**/*.spec.js'],
  },
})
