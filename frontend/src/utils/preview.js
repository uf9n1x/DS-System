/**
 * 文档预览渲染：docx → 净化后的 HTML，pdf → canvas。
 *
 * 为什么不用 iframe（二期 B3）：浏览器不支持 docx 内嵌渲染，PDF 又依赖
 * 各浏览器自带的查看器（内嵌 WebView 里常常直接触发下载或空白）。
 */

/** docx 允许保留的元素白名单（mammoth 输出的子集） */
const ALLOWED_TAGS = new Set([
  'P', 'H1', 'H2', 'H3', 'H4', 'H5', 'H6',
  'UL', 'OL', 'LI', 'TABLE', 'THEAD', 'TBODY', 'TR', 'TD', 'TH',
  'STRONG', 'EM', 'U', 'S', 'BR', 'HR', 'IMG', 'BLOCKQUOTE', 'CODE', 'PRE',
])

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
 * 净化 mammoth 产出的 HTML。
 *
 * 文档内容来自用户上传，直接 v-html 会有 XSS 风险。这里用 DOM 白名单重建：
 * 只保留 ALLOWED_TAGS，属性只保留 img 的 data:image/ 地址。
 *
 * @param {string} html mammoth 输出
 * @returns {string} 净化后的 HTML
 */
export function sanitizeDocxHtml(html) {
  if (!html) return ''
  const source = document.createElement('template')
  source.innerHTML = html
  const target = document.createElement('div')

  const walk = (node, parent) => {
    if (node.nodeType === Node.TEXT_NODE) {
      parent.appendChild(document.createTextNode(node.nodeValue))
      return
    }
    if (node.nodeType !== Node.ELEMENT_NODE) return

    const tag = node.tagName
    if (!ALLOWED_TAGS.has(tag)) {
      // 丢弃标签本身但保留文字，避免"整段消失"
      node.childNodes.forEach((child) => walk(child, parent))
      return
    }
    const clean = document.createElement(tag)
    if (tag === 'IMG') {
      const src = node.getAttribute('src') || ''
      if (!/^data:image\//i.test(src)) return
      clean.setAttribute('src', src)
      const alt = node.getAttribute('alt')
      if (alt) clean.setAttribute('alt', alt)
    }
    parent.appendChild(clean)
    node.childNodes.forEach((child) => walk(child, clean))
  }

  source.content.childNodes.forEach((child) => walk(child, target))
  return target.innerHTML
}

/**
 * 把 docx 二进制转成可安全渲染的 HTML。
 *
 * @param {ArrayBuffer|Blob} source 文件内容
 * @returns {Promise<{html: string, messages: string[]}>} 结果
 */
export async function renderDocx(source) {
  const { default: mammoth } = await import('mammoth')
  const buffer = source instanceof Blob ? await source.arrayBuffer() : source
  const result = await mammoth.convertToHtml({ arrayBuffer: buffer })
  const messages = (result.messages || [])
    .map((item) => item.message)
    .filter(Boolean)
  return {
    html: sanitizeDocxHtml(result.value || ''),
    messages,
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
 * @returns {Promise<{pageCount: number, rendered: number, truncated: boolean, destroy: Function}>}
 */
export async function renderPdf(blob, container) {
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

  const canvases = []
  for (let index = 1; index <= rendered; index += 1) {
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
    container.appendChild(canvas)
    canvases.push(canvas)
  }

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
