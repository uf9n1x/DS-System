/**
 * 文档预览渲染：docx → 接近 Word 原排版的页面，pdf → canvas。
 *
 * 为什么不用 iframe（二期 B3）：浏览器不支持 docx 内嵌渲染，PDF 又依赖
 * 各浏览器自带的查看器（内嵌 WebView 里常常直接触发下载或空白）。
 */

/** docx 预览上限：超过该体积直接提示下载 */
export const DOCX_MAX_BYTES = 20 * 1024 * 1024

/** PDF 预览上限 */
export const PDF_MAX_BYTES = 20 * 1024 * 1024
export const PDF_MAX_PAGES = 20
export const PDF_MAX_DPR = 2

/**
 * 判断文件是否可用 pdf 预览。
 *
 * @param {string} filename 文件名
 * @returns {boolean} 是否为 pdf
 */
export function isPdf(filename) {
  return /\.pdf$/i.test(filename || '')
}

/**
 * 判断文件是否可用 docx 预览。
 *
 * @param {string} filename 文件名
 * @returns {boolean} 是否为 docx
 */
export function isDocx(filename) {
  return /\.docx$/i.test(filename || '')
}

/**
 * 计算 docx 源的实际字节数。
 *
 * Blob 使用 size；ArrayBuffer 与 ArrayBufferView 使用 byteLength；
 * 无法识别的源返回 null，由调用方拒绝渲染，避免未知大小绕过 20MB 上限。
 *
 * @param {Blob|ArrayBuffer|ArrayBufferView|*} source 文件内容
 * @returns {number|null} 字节数；无法确定时为 null
 */
function getDocxSourceSize(source) {
  if (typeof source?.size === 'number' && Number.isFinite(source.size)) {
    return source.size
  }
  if (source instanceof ArrayBuffer) return source.byteLength
  if (ArrayBuffer.isView(source)) return source.byteLength
  if (typeof source === 'string') return new Blob([source]).size
  return null
}

/**
 * 清空 docx 正文与样式容器，避免失败或版本切换残留。
 *
 * @param {HTMLElement} container 正文容器
 * @param {HTMLElement|null} styleContainer 样式容器
 */
function clearDocxContainers(container, styleContainer) {
  container.innerHTML = ''
  if (styleContainer) styleContainer.innerHTML = ''
}

/**
 * 把 docx 渲染为接近 Word 原排版的 HTML。
 *
 * 为什么用 docx-preview：mammoth 只保留语义结构，字体/字号/颜色/对齐/分页
 * 全部丢失。docx-preview 直接解析 OOXML 并按样式表渲染，视觉更接近原文件。
 *
 * @param {Blob|ArrayBuffer} source 文件内容
 * @param {HTMLElement} container 正文容器
 * @param {HTMLElement|null} styleContainer 样式容器，隔离 docx 样式避免污染全局
 * @returns {Promise<void>}
 */
export async function renderDocxTo(source, container, styleContainer = null) {
  const size = getDocxSourceSize(source)
  if (size === null) {
    throw new Error('无法读取文件大小，已拒绝预览，请下载后查看')
  }
  if (size > DOCX_MAX_BYTES) {
    throw new Error('docx 文件超过 20MB，请下载后查看')
  }
  const { renderAsync } = await import('docx-preview')
  clearDocxContainers(container, styleContainer)
  try {
    await renderAsync(source, container, styleContainer, {
      className: 'docx',
      inWrapper: true,
      breakPages: true,
      renderHeaders: true,
      renderFooters: true,
      renderFootnotes: true,
      renderEndnotes: true,
      renderComments: false,
      renderAltChunks: false,
      useBase64URL: true,
    })
  } catch (error) {
    clearDocxContainers(container, styleContainer)
    throw error
  }
}

/**
 * 在给定容器里渲染 PDF。
 *
 * 约定（规格 3.2）：只渲染前 PDF_MAX_PAGES 页；超过 PDF_MAX_BYTES 不渲染；
 * dpr 上限 PDF_MAX_DPR；返回的句柄可在清理时调用 destroy。
 *
 * @param {Blob} blob PDF 内容
 * @param {HTMLElement} container 承载 canvas 的容器
 * @param {{isCancelled?: () => boolean}} [options] 取消检查，切换文档时中止旧渲染
 * @returns {Promise<{pageCount: number, rendered: number, truncated: boolean, destroy: Function}>}
 */
export async function renderPdf(blob, container, options = {}) {
  const isCancelled = options.isCancelled || (() => false)
  if (!blob || blob.size > PDF_MAX_BYTES) {
    throw new Error('PDF 文件超过 20MB，请下载后查看')
  }
  const pdfjs = await import('pdfjs-dist')
  // Vite 环境下必须显式指定 worker，否则 pdfjs 找不到 pdf.worker.mjs，
  // 会静默失败（表现为"无法预览"）。?url 让 Vite 把它作为静态资源发出。
  const workerUrl = (
    await import('pdfjs-dist/build/pdf.worker.min.mjs?url')
  ).default
  pdfjs.GlobalWorkerOptions.workerSrc = workerUrl
  const data = new Uint8Array(await blob.arrayBuffer())
  const task = pdfjs.getDocument({ data, disableFontFace: false })
  const pdf = await task.promise
  const pageCount = pdf.numPages
  const rendered = Math.min(pageCount, PDF_MAX_PAGES)
  const dpr = Math.min(window.devicePixelRatio || 1, PDF_MAX_DPR)
  const width = container.clientWidth || 720

  // 先渲染到未挂载的临时容器，全部完成后再一次性替换可视容器。
  // 为什么：逐页 append 到可视容器时，若期间发生切换文档/版本，旧渲染不会
  // 被取消，它会继续把后面的页追加进新文档的容器，造成页序错乱、前几页丢失
  // （用户看到的就是"预览从第 N 页开始"）。
  const staging = document.createElement('div')
  staging.className = 'reader__pdf-pages'
  const canvases = []
  for (let index = 1; index <= rendered; index += 1) {
    // 已切换文档：立即停止，别把剩余页渲染进别人的容器
    if (isCancelled()) {
      canvases.forEach((canvas) => canvas.remove())
      try { await pdf.destroy() } catch (error) { /* 已销毁，忽略 */ }
      return null
    }
    const page = await pdf.getPage(index)
    const baseViewport = page.getViewport({ scale: 1 })
    const scale = Math.max(width / baseViewport.width, 0.2)
    const viewport = page.getViewport({ scale })
    const canvas = document.createElement('canvas')
    canvas.className = 'pdf-page'
    canvas.width = Math.floor(viewport.width * dpr)
    canvas.height = Math.floor(viewport.height * dpr)
    canvas.style.width = `${Math.floor(viewport.width)}px`
    canvas.style.height = `${Math.floor(viewport.height)}px`
    const context = canvas.getContext('2d')
    await page.render({
      canvasContext: context,
      viewport,
      transform: dpr === 1 ? null : [dpr, 0, 0, dpr, 0, 0],
    }).promise
    staging.appendChild(canvas)
    canvases.push(canvas)
  }
  if (isCancelled()) {
    canvases.forEach((canvas) => canvas.remove())
    try { await pdf.destroy() } catch (error) { /* 已销毁，忽略 */ }
    return null
  }
  // 原子替换，旧渲染即使还在跑也污染不到可视容器
  container.replaceChildren(...staging.childNodes)

  return {
    pageCount,
    rendered,
    truncated: pageCount > rendered,
    /**
     * 释放 PDF 资源与 canvas，避免切换版本后内存不回收。
     */
    async destroy() {
      canvases.forEach((canvas) => canvas.remove())
      try {
        await pdf.destroy()
      } catch (error) {
        // 已销毁时 pdfjs 会抛异常，忽略即可
      }
    },
  }
}
