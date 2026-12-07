/**
 * 节点类型展示元数据。
 *
 * 类型识别采用「图标形状 + 文本徽章 + 辅助色」三重编码：
 * 颜色只做辅助，徽章文字始终可读，色盲用户也能区分类型。
 * 未知扩展名统一回退 FILE，不抛错。
 */

const DOCUMENT_TYPES = {
  md: { key: 'markdown', label: 'Markdown', badge: 'MD', icon: 'document', tone: 'var(--type-text)' },
  markdown: { key: 'markdown', label: 'Markdown', badge: 'MD', icon: 'document', tone: 'var(--type-text)' },
  txt: { key: 'text', label: '纯文本', badge: 'TXT', icon: 'document', tone: 'var(--type-text)' },
  pdf: { key: 'pdf', label: 'PDF', badge: 'PDF', icon: 'document', tone: 'var(--type-pdf)' },
  doc: { key: 'word', label: 'Word', badge: 'DOC', icon: 'document', tone: 'var(--type-word)' },
  docx: { key: 'word', label: 'Word', badge: 'DOC', icon: 'document', tone: 'var(--type-word)' },
  xls: { key: 'excel', label: 'Excel', badge: 'XLS', icon: 'grid', tone: 'var(--type-excel)' },
  xlsx: { key: 'excel', label: 'Excel', badge: 'XLS', icon: 'grid', tone: 'var(--type-excel)' },
  csv: { key: 'excel', label: 'CSV', badge: 'XLS', icon: 'grid', tone: 'var(--type-excel)' },
  ppt: { key: 'ppt', label: 'PPT', badge: 'PPT', icon: 'presentation', tone: 'var(--type-ppt)' },
  pptx: { key: 'ppt', label: 'PPT', badge: 'PPT', icon: 'presentation', tone: 'var(--type-ppt)' },
  jpg: { key: 'image', label: '图片', badge: 'IMG', icon: 'image', tone: 'var(--type-image)' },
  jpeg: { key: 'image', label: '图片', badge: 'IMG', icon: 'image', tone: 'var(--type-image)' },
  png: { key: 'image', label: '图片', badge: 'IMG', icon: 'image', tone: 'var(--type-image)' },
  gif: { key: 'image', label: '图片', badge: 'IMG', icon: 'image', tone: 'var(--type-image)' },
  webp: { key: 'image', label: '图片', badge: 'IMG', icon: 'image', tone: 'var(--type-image)' },
  bmp: { key: 'image', label: '图片', badge: 'IMG', icon: 'image', tone: 'var(--type-image)' },
  svg: { key: 'image', label: '图片', badge: 'IMG', icon: 'image', tone: 'var(--type-image)' },
  zip: { key: 'archive', label: '压缩包', badge: 'ZIP', icon: 'archive', tone: 'var(--type-archive)' },
  rar: { key: 'archive', label: '压缩包', badge: 'ZIP', icon: 'archive', tone: 'var(--type-archive)' },
  '7z': { key: 'archive', label: '压缩包', badge: 'ZIP', icon: 'archive', tone: 'var(--type-archive)' },
  tar: { key: 'archive', label: '压缩包', badge: 'ZIP', icon: 'archive', tone: 'var(--type-archive)' },
  gz: { key: 'archive', label: '压缩包', badge: 'ZIP', icon: 'archive', tone: 'var(--type-archive)' },
}

/**
 * 从小写扩展名或文件名中取扩展名（不含点）。
 *
 * @param {string} value 扩展名或文件名
 * @returns {string} 小写扩展名
 */
function normalizeExtension(value) {
  const text = String(value || '').trim().toLowerCase()
  const match = /\.([a-z0-9]+)$/.exec(text)
  if (match) return match[1]
  return /^[a-z0-9]+$/.test(text) ? text : ''
}

/**
 * 计算节点的类型展示元数据。
 *
 * @param {object} node 节点对象（/tree 或 /children 返回）
 * @returns {{key: string, label: string, badge: string, icon: string, tone: string, metrics: string}} 类型元数据
 */
export function nodeTypeMeta(node) {
  const item = node || {}
  if (item.node_type === 'category') {
    return {
      key: 'category',
      label: '分类',
      badge: '',
      icon: 'folder',
      tone: 'var(--type-category)',
      metrics: Number.isFinite(item.child_count) ? `${item.child_count} 项` : '',
    }
  }
  if (item.node_type === 'table') {
    const parts = []
    if (Number.isFinite(item.field_count)) parts.push(`${item.field_count} 字段`)
    if (Number.isFinite(item.row_count)) parts.push(`${item.row_count} 行`)
    return {
      key: 'table',
      label: '资料表',
      badge: '库表',
      icon: 'table',
      tone: 'var(--type-table)',
      metrics: parts.join(' · '),
    }
  }
  if (item.node_type === 'document') {
    const extension = normalizeExtension(item.extension || item.filename)
    const type = DOCUMENT_TYPES[extension]
    if (type) {
      return {
        ...type,
        metrics: extension ? extension.toUpperCase() : '',
      }
    }
    if (item.file_kind === 'image') {
      return {
        key: 'image',
        label: '图片',
        badge: 'IMG',
        icon: 'image',
        tone: 'var(--type-image)',
        metrics: '',
      }
    }
    return {
      key: 'file',
      label: '文件',
      badge: 'FILE',
      icon: 'archive',
      tone: 'var(--type-archive)',
      metrics: extension ? extension.toUpperCase() : '',
    }
  }
  return {
    key: 'file',
    label: '文件',
    badge: 'FILE',
    icon: 'archive',
    tone: 'var(--type-archive)',
    metrics: '',
  }
}

export default nodeTypeMeta
