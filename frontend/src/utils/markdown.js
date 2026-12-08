import MarkdownIt from 'markdown-it'
import DOMPurify from 'dompurify'

// markdown-it 关闭原始 HTML，避免上传文档里的标签绕过后续净化
const md = new MarkdownIt({ html: false, linkify: true })

// 仅保留阅读场景需要的标签；style/class 与事件属性由净化器剔除
const ALLOWED_TAGS = [
  'p', 'br', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
  'strong', 'em', 'del', 's', 'blockquote',
  'ul', 'ol', 'li', 'pre', 'code', 'hr',
  'table', 'thead', 'tbody', 'tr', 'th', 'td',
  'a', 'img',
]

const ALLOWED_ATTR = [
  'href', 'src', 'alt', 'title',
  'target', 'rel', 'loading', 'referrerpolicy',
  'colspan', 'rowspan',
]

/**
 * 判断图片地址是否为可渲染的外链或内嵌图片。
 *
 * @param {string} src 图片地址
 * @returns {boolean} 是否允许输出 <img>
 */
function isRenderableImageSource(src) {
  const value = (src || '').trim()
  return /^https?:\/\//i.test(value)
    || /^data:image\//i.test(value)
    // 文档内嵌图片：/api/documents/<id>/images/<name>?exp=&sig=
    || /^\/api\/documents\/\d+\/images\/[A-Za-z0-9_-]+\.(png|jpe?g|gif|webp)\?/.test(value)
}

/**
 * 把 Markdown 文本渲染为净化后的 HTML。
 *
 * 解析使用 markdown-it（禁用原始 HTML），净化使用 DOMPurify；
 * 净化后再统一处理链接与图片策略，避免把处理逻辑暴露给不受信输入。
 *
 * @param {string} text Markdown 原文
 * @returns {string} 可安全用于 v-html 的 HTML 字符串；失败时返回空串
 */
export function renderMarkdown(text) {
  try {
    const rawHtml = md.render(text || '')
    const cleanHtml = DOMPurify.sanitize(rawHtml, {
      ALLOWED_TAGS,
      ALLOWED_ATTR,
      FORBID_TAGS: [
        'script', 'iframe', 'style', 'object', 'embed',
        'form', 'input', 'textarea', 'select', 'button',
      ],
      FORBID_ATTR: ['class', 'style'],
      ALLOW_DATA_ATTR: false,
      ALLOW_ARIA_ATTR: false,
      ALLOW_UNKNOWN_PROTOCOLS: false,
    })

    const container = document.createElement('div')
    container.innerHTML = cleanHtml

    // 外链统一新窗口打开，并断开 opener 引用
    container.querySelectorAll('a[href]').forEach((anchor) => {
      anchor.setAttribute('target', '_blank')
      anchor.setAttribute('rel', 'noopener noreferrer')
    })

    // 图片：可访问地址补安全属性；相对路径无资源可解析，改为文本占位
    container.querySelectorAll('img').forEach((image) => {
      const src = image.getAttribute('src') || ''
      if (!isRenderableImageSource(src)) {
        const alt = (image.getAttribute('alt') || '').trim()
        const label = alt || src
        image.replaceWith(
          document.createTextNode(
            `（图片：${label} — 相对路径图片需改为可访问链接）`
          )
        )
        return
      }
      image.setAttribute('loading', 'lazy')
      image.setAttribute('referrerpolicy', 'no-referrer')
    })

    return container.innerHTML
  } catch {
    // 渲染/净化失败时宁可空内容，也不把未净化 HTML 交给 v-html
    return ''
  }
}
