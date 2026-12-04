import { createApp } from 'vue'
import '@fontsource/manrope/500.css'
import '@fontsource/manrope/600.css'
import '@fontsource/manrope/700.css'
import '@fontsource/noto-sans-sc/chinese-simplified-400.css'
import '@fontsource/noto-sans-sc/chinese-simplified-500.css'
import '@fontsource/jetbrains-mono/400.css'
import './styles/tokens.css'
import './styles/glass.css'
import './styles/motion.css'
import './style.css'
import App from './App.vue'
import router from './router'
import pinia from './store'

// 创建并挂载应用，鉴权统一由 src/api/client.js 处理
createApp(App).use(router).use(pinia).mount('#app')
