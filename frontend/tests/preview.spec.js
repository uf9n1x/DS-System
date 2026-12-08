// @vitest-environment jsdom
import { beforeEach, describe, expect, it, vi } from 'vitest'

const renderAsync = vi.fn()
const getDocument = vi.fn()

vi.mock('docx-preview', () => ({
  renderAsync: (...args) => renderAsync(...args),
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
  DOCX_MAX_BYTES,
  PDF_MAX_BYTES,
  PDF_MAX_PAGES,
  isDocx,
  isPdf,
  renderDocxTo,
  renderPdf,
} = await import('../src/utils/preview.js')

beforeEach(() => {
  renderAsync.mockReset()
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

describe('renderDocxTo', () => {
  it('超过 20MB 直接拒绝，不调用渲染器', async () => {
    const blob = { size: DOCX_MAX_BYTES + 1 }
    await expect(
      renderDocxTo(blob, document.createElement('div')),
    ).rejects.toThrow('20MB')
    expect(renderAsync).not.toHaveBeenCalled()
  })

  it('超过 20MB 的 ArrayBuffer 直接拒绝，不调用渲染器', async () => {
    const source = new ArrayBuffer(DOCX_MAX_BYTES + 1)

    await expect(
      renderDocxTo(source, document.createElement('div')),
    ).rejects.toThrow('20MB')

    expect(renderAsync).not.toHaveBeenCalled()
  })

  it('未知大小的对象直接拒绝，不调用渲染器', async () => {
    await expect(
      renderDocxTo({ data: 'unknown' }, document.createElement('div')),
    ).rejects.toThrow('无法读取文件大小')

    expect(renderAsync).not.toHaveBeenCalled()
  })

  it('渲染到正文容器，样式写入独立样式容器', async () => {
    renderAsync.mockResolvedValue(undefined)
    const body = document.createElement('div')
    const style = document.createElement('div')

    await renderDocxTo(new Blob(['x']), body, style)

    expect(renderAsync).toHaveBeenCalledTimes(1)
    expect(renderAsync.mock.calls[0][1]).toBe(body)
    expect(renderAsync.mock.calls[0][2]).toBe(style)
  })

  it('关闭 altChunks 与批注，避免内嵌 HTML 注入', async () => {
    renderAsync.mockResolvedValue(undefined)
    await renderDocxTo(new Blob(['x']), document.createElement('div'))

    const options = renderAsync.mock.calls[0][3]
    expect(options.renderAltChunks).toBe(false)
    expect(options.renderComments).toBe(false)
    expect(options.useBase64URL).toBe(true)
  })

  it('渲染前清空容器，避免版本切换残留', async () => {
    renderAsync.mockResolvedValue(undefined)
    const body = document.createElement('div')
    body.innerHTML = '<p>旧版本</p>'

    await renderDocxTo(new Blob(['x']), body)

    expect(body.innerHTML).toBe('')
  })

  it('渲染失败时错误向上传播，且容器不残留半成品', async () => {
    renderAsync.mockImplementation(async (source, body, style) => {
      body.innerHTML = '<p>半成品</p>'
      if (style) style.innerHTML = '<style>.partial{color:red}</style>'
      throw new Error('broken docx')
    })
    const body = document.createElement('div')
    const style = document.createElement('div')

    await expect(
      renderDocxTo(new Blob(['x']), body, style),
    ).rejects.toThrow('broken docx')

    expect(body.innerHTML).toBe('')
    expect(style.innerHTML).toBe('')
  })

  it('ArrayBuffer 无 size 字段时不会被误判超限', async () => {
    renderAsync.mockResolvedValue(undefined)
    const body = document.createElement('div')

    await renderDocxTo(new ArrayBuffer(16), body)

    expect(renderAsync).toHaveBeenCalledTimes(1)
    expect(renderAsync.mock.calls[0][0]).toBeInstanceOf(ArrayBuffer)
  })

  it('渲染前清空样式容器，避免版本切换残留旧样式', async () => {
    renderAsync.mockResolvedValue(undefined)
    const body = document.createElement('div')
    const style = document.createElement('div')
    style.innerHTML = '<style>.old{color:red}</style>'

    await renderDocxTo(new Blob(['x']), body, style)

    expect(style.innerHTML).toBe('')
  })

  it('开启分页、页眉页脚脚注等关键排版选项', async () => {
    renderAsync.mockResolvedValue(undefined)
    await renderDocxTo(new Blob(['x']), document.createElement('div'))

    const options = renderAsync.mock.calls[0][3]
    expect(options.className).toBe('docx')
    expect(options.inWrapper).toBe(true)
    expect(options.breakPages).toBe(true)
    expect(options.renderHeaders).toBe(true)
    expect(options.renderFooters).toBe(true)
    expect(options.renderFootnotes).toBe(true)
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
