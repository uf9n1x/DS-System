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
    const raw = JSON.stringify(error.response?.data || {})
    const tokenInvalid = status === 401
      || (status === 400 && (
        message.includes('令牌')
        || /claims verification failed|token/i.test(raw)
      ))
    if (tokenInvalid) {
      localStorage.removeItem('token')
      localStorage.removeItem('user')
      if (!window.location.pathname.startsWith('/login')) {
        const next = encodeURIComponent(
          `${window.location.pathname}${window.location.search}`
        )
        window.location.href = `/login?reason=session-expired&next=${next}`
      }
    }
    return Promise.reject(error)
  }
)

// 把后端错误转换为可直接展示的文案
export function errorMessage(error, fallback = '操作失败') {
  return error?.response?.data?.error || fallback
}

/**
 * 以带鉴权的方式请求二进制资源。
 *
 * 浏览器直接打开 /api 链接不会携带 Authorization 头，
 * 因此下载与预览必须先经 axios 取回 Blob，再转成本地 URL。
 *
 * @param {string} url 以 /api 开头的后端地址
 * @param {object} [params] 查询参数
 * @returns {Promise<Blob>} 二进制内容
 */
export async function fetchBlob(url, params) {
  const path = url.replace(/^\/api/, '')
  try {
    const response = await client.get(path, { params, responseType: 'blob' })
    return response.data
  } catch (error) {
    await attachBlobError(error)
    throw error
  }
}

/**
 * 取回二进制资源，同时把响应头一起返回。
 *
 * 导出接口会带 `X-Export-Rows`（总行数）与 `X-Export-Hint`（大数据量提示），
 * 前端需要它们来显示"正在导出 N 行"，因此单独提供一个带头的版本。
 *
 * @param {string} url 以 /api 开头的后端地址
 * @param {object} [params] 查询参数
 * @returns {Promise<{blob: Blob, headers: object}>} 内容与响应头
 */
export async function fetchBlobWithMeta(url, params) {
  const path = url.replace(/^\/api/, '')
  try {
    const response = await client.get(path, { params, responseType: 'blob' })
    return { blob: response.data, headers: response.headers || {} }
  } catch (error) {
    await attachBlobError(error)
    throw error
  }
}

/**
 * 把 Blob 形式的错误响应还原为 JSON，便于展示后端真实原因。
 *
 * 二进制请求失败时 axios 仍按 Blob 解析响应体，直接读 data.error
 * 会拿到 undefined，界面只能显示兜底文案。
 *
 * @param {object} error axios 错误对象
 * @returns {Promise<void>}
 */
async function attachBlobError(error) {
  const data = error?.response?.data
  if (!(data instanceof Blob)) return
  try {
    const text = await data.text()
    error.response.data = JSON.parse(text)
  } catch {
    // 非 JSON 错误体保持原样，由调用方使用兜底文案
  }
}

/**
 * 触发浏览器下载一个已取回的 Blob。
 *
 * @param {Blob} blob 二进制内容
 * @param {string} filename 保存文件名
 * @returns {void}
 */
export function saveBlob(blob, filename) {
  const href = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = href
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  setTimeout(() => URL.revokeObjectURL(href), 1000)
}

export default client
