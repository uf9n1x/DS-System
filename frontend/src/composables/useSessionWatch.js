import client from '../api/client'

/**
 * 定时校验登录态。
 *
 * 单点登录会在他处登录时顶掉旧令牌；仅靠业务请求发现会滞后，
 * 因此定时轻量请求 `/auth/me`，让 401 拦截器及时跳转登录页。
 *
 * @param {{ interval?: number }} [options] 轮询间隔，默认 30 秒
 * @returns {() => void} 停止轮询
 */
export function startSessionWatch(options = {}) {
  const interval = options.interval ?? 30000
  let timer = null

  // 只在已登录且页面可见时校验，避免无意义请求
  async function tick() {
    if (!localStorage.getItem('token')) return
    if (typeof document !== 'undefined' && document.hidden) return
    try {
      await client.get('/auth/me')
    } catch {
      // 401 已由响应拦截器统一处理，这里不再重复提示
    }
  }

  timer = setInterval(tick, interval)

  // 从后台切回前台时立即校验一次
  function onVisible() {
    if (!document.hidden) tick()
  }
  if (typeof document !== 'undefined') {
    document.addEventListener('visibilitychange', onVisible)
  }

  return () => {
    if (timer) clearInterval(timer)
    timer = null
    if (typeof document !== 'undefined') {
      document.removeEventListener('visibilitychange', onVisible)
    }
  }
}
