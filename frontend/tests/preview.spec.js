// @vitest-environment jsdom
import { beforeEach, describe, expect, it, vi } from 'vitest'

const mammothConvert = vi.fn()
const getDocument = vi.fn()

vi.mock('mammoth', () => ({
  default: { convertToHtml: (...args) => mammothConvert(...args) },
}))

vi.mock('pdfjs-dist', () => ({
  getDocument: (...args) => getDocument(...args),
  GlobalWorkerOptions: { workerSrc: '' },
}))

// Vite 的 ?url 导入在 vitest 下返回一个模块；这里给出可预测的地址
vi.mock('pdfjs-dist/build/pdf.worker.min.mjs?url', () => ({
  default: '/pdf.worker.min.mjs',
}))

const {
  PDF_MAX_BYTES,
  PDF_MAX_PAGES,
  isDocx,
  isPdf,
  renderDocx,
  renderPdf,
  sanitizeDocxHtml,
} = await import('../src/utils/preview.js')

beforeEach(() => {
  mammothConvert.mockReset()
  getDocument.mockReset()
})

describe('格式判定', () => {
  it('识别 pdf/docx 且大小写不敏感', () => {
    expect(isPdf('说明.PDF')).toBe(true)
    expect(isDocx('报告.DocX')).toBe(true)
    expect(isPdf('报告.docx')).toBe(false)
    expect(isDocx('报告.pdf')).toBe(false)
    expect(isPdf('')).toBe(false)
  })
})

describe('docx HTML 净化', () => {
  it('保留白名单标签', () => {
    const html = sanitizeDocxHtml('<h1>标题</h1><p>正文<strong>加粗</strong></p><table><tr><td>格</td></tr></table>')
    expect(html).toContain('<h1>标题</h1>')
    expect(html).toContain('<strong>加粗</strong>')
    expect(html).toContain('<td>格</td>')
  })

  it('剥离 script 与内联事件属性', () => {
    const html = sanitizeDocxHtml('<div><script>alert(1)</script><p onclick="alert(2)">安全</p></div>')
    expect(html).not.toContain('script')
    expect(html).not.toContain('onclick')
    expect(html).toContain('安全')
  })

  it('丢弃非 data:image 的 img 地址', () => {
    const html = sanitizeDocxHtml('<img src="javascript:alert(1)"><img src="data:image/png;base64,AAA">')
    expect(html).not.toContain('javascript:')
    expect(html).toContain('data:image/png;base64,AAA')
  })

  it('剥离 style 与 class，避免覆盖站点样式', () => {
    const html = sanitizeDocxHtml('<p style="color:red" class="x">文字</p>')
    expect(html).toBe('<p>文字</p>')
  })

  it('丢弃未知标签但保留其文字', () => {
    const html = sanitizeDocxHtml('<marquee>跑马灯</marquee>')
    expect(html).toBe('跑马灯')
  })

  it('空输入返回空串', () => {
    expect(sanitizeDocxHtml('')).toBe('')
    expect(sanitizeDocxHtml(null)).toBe('')
  })
})

describe('renderDocx', () => {
  it('返回净化后的 html 与警告信息', async () => {
    mammothConvert.mockResolvedValue({
      value: '<h1>报告</h1><script>x</script>',
      messages: [{ message: 'unsupported style' }, { message: null }],
    })

    const result = await renderDocx(new ArrayBuffer(8))

    expect(result.html).toContain('<h1>报告</h1>')
    expect(result.html).not.toContain('script')
    expect(result.messages).toEqual(['unsupported style'])
  })

  it('接受 Blob 输入', async () => {
    mammothConvert.mockResolvedValue({ value: '<p>blob</p>', messages: [] })
    const result = await renderDocx(new Blob(['x']))
    expect(result.html).toContain('blob')
  })
})

describe('renderPdf', () => {
  function fakePdf(pageCount) {
    const destroy = vi.fn().mockResolvedValue(undefined)
    const renderPromise = Promise.resolve()
    return {
      numPages: pageCount,
      destroy,
      getPage: vi.fn().mockResolvedValue({
        getViewport: ({ scale }) => ({ width: 600 * scale, height: 800 * scale }),
        render: () => ({ promise: renderPromise }),
      }),
    }
  }

  it('超过 20MB 直接拒绝，不进入渲染', async () => {
    const blob = { size: PDF_MAX_BYTES + 1 }
    await expect(renderPdf(blob, document.createElement('div'))).rejects.toThrow('20MB')
    expect(getDocument).not.toHaveBeenCalled()
  })

  it('只渲染前 20 页并标记 truncated', async () => {
    const pdf = fakePdf(35)
    getDocument.mockReturnValue({ promise: Promise.resolve(pdf) })
    const container = document.createElement('div')
    Object.defineProperty(container, 'clientWidth', { value: 600 })

    const result = await renderPdf(new Blob(['pdf']), container)

    expect(result.rendered).toBe(PDF_MAX_PAGES)
    expect(result.pageCount).toBe(35)
    expect(result.truncated).toBe(true)
    expect(container.querySelectorAll('canvas.pdf-page')).toHaveLength(PDF_MAX_PAGES)
  })

  it('页数不足上限时全部渲染', async () => {
    const pdf = fakePdf(3)
    getDocument.mockReturnValue({ promise: Promise.resolve(pdf) })
    const container = document.createElement('div')
    Object.defineProperty(container, 'clientWidth', { value: 600 })

    const result = await renderPdf(new Blob(['pdf']), container)

    expect(result.rendered).toBe(3)
    expect(result.truncated).toBe(false)
  })

  it('destroy 清理 canvas 并调用 pdf.destroy', async () => {
    const pdf = fakePdf(2)
    getDocument.mockReturnValue({ promise: Promise.resolve(pdf) })
    const container = document.createElement('div')
    Object.defineProperty(container, 'clientWidth', { value: 600 })

    const handle = await renderPdf(new Blob(['pdf']), container)
    await handle.destroy()

    expect(container.querySelectorAll('canvas')).toHaveLength(0)
    expect(pdf.destroy).toHaveBeenCalled()
  })

  it('dpr 上限为 2（避免高分辨率屏幕显存爆）', async () => {
    const pdf = fakePdf(1)
    getDocument.mockReturnValue({ promise: Promise.resolve(pdf) })
    const container = document.createElement('div')
    Object.defineProperty(container, 'clientWidth', { value: 600 })
    const original = window.devicePixelRatio
    Object.defineProperty(window, 'devicePixelRatio', { value: 4, configurable: true })

    const handle = await renderPdf(new Blob(['pdf']), container)
    const canvas = container.querySelector('canvas')
    // 600 宽 × scale 1 → 基础 600，dpr 取 2 后为 1200（而不是 2400）
    expect(canvas.width).toBe(1200)
    await handle.destroy()
    Object.defineProperty(window, 'devicePixelRatio', { value: original, configurable: true })
  })
})
