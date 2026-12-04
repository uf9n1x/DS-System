/**
 * 统一前端错误日志。
 *
 * 为什么不用裸 `console.error`（阶段十一 O-005）：直接把 axios error 对象打进去，
 * 会把完整响应体（可能含节点名、用户名、路径）留在浏览器控制台与截图里。
 * 这里只保留「状态码 + request_id + 文案」，便于报障又不泄露内容。
 *
 * @param {string} scope 出错场景，例如 '登录失败'
 * @param {unknown} error 捕获到的异常（通常是 axios error）
 */
export function logError(scope, error) {
  const status = error?.response?.status ?? '-'
  const requestId = error?.response?.headers?.['x-request-id']
    || error?.response?.data?.request_id
    || '-'
  const message = error?.response?.data?.error || error?.message || '未知错误'
  // 只输出结构化摘要，不输出响应体
  console.warn(`[${scope}] status=${status} request_id=${requestId} message=${message}`)
}

export default { logError }
