// 权限档位到中文文案的统一映射；未知值原样返回，避免静默丢失信息
const PERMISSION_LABELS = {
  view: '只读',
  edit: '可编辑',
  manage: '可管理',
}

// 权限档位对应的徽章配色；未知值使用中性灰
const PERMISSION_TONES = {
  view: 'bg-info-100 text-info-700',
  edit: 'bg-warning-100 text-warning-700',
  manage: 'bg-success-100 text-success-700',
}

/**
 * 把权限枚举转换为界面展示的中文文案。
 *
 * @param {string|null|undefined} value 权限枚举
 * @returns {string} 中文文案；未知值原样返回，空值返回空字符串
 */
export function permissionLabel(value) {
  if (value === null || value === undefined) return ''
  return PERMISSION_LABELS[value] ?? value
}

/**
 * 返回权限徽章使用的配色类名。
 *
 * @param {string|null|undefined} value 权限枚举
 * @returns {string} Tailwind 颜色类名
 */
export function permissionTone(value) {
  return PERMISSION_TONES[value] || 'bg-slate-100 text-slate-500'
}
