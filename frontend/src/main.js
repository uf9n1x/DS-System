import { createApp } from 'vue'
import './style.css'
import App from './App.vue'
import router from './router'
import pinia from './store'

// 创建并挂载应用，鉴权统一由 src/api/client.js 处理
createApp(App).use(router).use(pinia).mount('#app')
