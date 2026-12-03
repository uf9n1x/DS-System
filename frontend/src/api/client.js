import axios from 'axios'

// 创建统一 axios 实例，所有请求走 /api 前缀
const client = axios.create({
  baseURL: '/api',
  timeout: 60000,
})

// 请求拦截器：自动附加 JWT
client.interceptors.request.use((config) => {
  const token = localStorage.getItem('token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// 响应拦截器：401 清理登录态并跳转登录
client.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = error.response?.status
    const message = error.response?.data?.error || ''
    const tokenInvalid = status === 401
      || (status === 400 && message.includes('令牌'))
    if (tokenInvalid) {
      localStorage.removeItem('token')
      localStorage.removeItem('user')
      if (!window.location.pathname.startsWith('/login')) {
        window.location.href = '/login'
      }
    }
    return Promise.reject(error)
  }
)

// 把后端错误转换为可直接展示的文案
export function errorMessage(error, fallback = '操作失败') {
  return error?.response?.data?.error || fallback
}

export default client
