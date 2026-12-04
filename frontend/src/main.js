import { createApp } from 'vue'
import '@fontsource/manrope/latin-500.css'
import '@fontsource/manrope/latin-600.css'
import '@fontsource/manrope/latin-700.css'
import '@fontsource/jetbrains-mono/latin-400.css'
import './styles/tokens.css'
import './styles/glass.css'
import './styles/motion.css'
import './style.css'
import App from './App.vue'
import router from './router'
import pinia from './store'

// 创建并挂载应用，鉴权统一由 src/api/client.js 处理
createApp(App).use(router).use(pinia).mount('#app')
