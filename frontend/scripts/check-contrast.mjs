/**
 * 设计令牌对比度校验：正文、次级文字、徽章与状态色必须 ≥ 4.5:1。
 *
 * 直接读取 tokens.css，避免脚本与样式各维护一份色值。
 */
import { readFileSync } from 'node:fs'

const css = readFileSync(new URL('../src/styles/tokens.css', import.meta.url), 'utf8')

/**
 * 从 tokens.css 读取指定 CSS 变量。
 *
 * @param {string} name 变量名（含 --）
 * @returns {string} 变量值
 */
function token(name) {
  const match = new RegExp(`${name}:\\s*([^;]+);`).exec(css)
  if (!match) throw new Error(`找不到令牌 ${name}`)
  return match[1].trim()
}

/**
 * 解析 hex / rgba 颜色。
 *
 * @param {string} value CSS 颜色
 * @returns {{r: number, g: number, b: number, a: number}} RGBA 分量
 */
function parseColor(value) {
  if (value.startsWith('#')) {
    const hex = value.slice(1)
    const full = hex.length === 3 ? hex.split('').map((char) => char + char).join('') : hex
    return {
      r: parseInt(full.slice(0, 2), 16),
      g: parseInt(full.slice(2, 4), 16),
      b: parseInt(full.slice(4, 6), 16),
      a: 1,
    }
  }
  const match = /rgba?\(([^)]+)\)/.exec(value)
  if (!match) throw new Error(`无法解析颜色 ${value}`)
  const [r, g, b, a = '1'] = match[1].split(',').map((item) => item.trim())
  return { r: Number(r), g: Number(g), b: Number(b), a: Number(a) }
}

/**
 * 把半透明前景合成到不透明背景上。
 *
 * @param {object} foreground 前景颜色
 * @param {object} background 背景颜色
 * @returns {{r: number, g: number, b: number, a: number}} 合成后的颜色
 */
function composite(foreground, background) {
  if (foreground.a >= 1) return foreground
  return {
    r: foreground.r * foreground.a + background.r * (1 - foreground.a),
    g: foreground.g * foreground.a + background.g * (1 - foreground.a),
    b: foreground.b * foreground.a + background.b * (1 - foreground.a),
    a: 1,
  }
}

/**
 * 计算相对亮度。
 *
 * @param {{r: number, g: number, b: number}} color RGB 颜色
 * @returns {number} 相对亮度
 */
function luminance(color) {
  const channel = (value) => {
    const normalized = value / 255
    return normalized <= 0.03928
      ? normalized / 12.92
      : ((normalized + 0.055) / 1.055) ** 2.4
  }
  return 0.2126 * channel(color.r) + 0.7152 * channel(color.g) + 0.0722 * channel(color.b)
}

/**
 * 计算两色对比度。
 *
 * @param {string} foreground 前景令牌值
 * @param {string} background 背景令牌值
 * @param {string} [base] 半透明背景的合成底色
 * @returns {number} 对比度
 */
function ratio(foreground, background, base = raised) {
  const backBase = parseColor(base)
  const parsedBack = parseColor(background)
  const back = parsedBack.a < 1 ? composite(parsedBack, backBase) : parsedBack
  const front = composite(parseColor(foreground), back)
  const light = Math.max(luminance(front), luminance(back))
  const dark = Math.min(luminance(front), luminance(back))
  return (light + 0.05) / (dark + 0.05)
}

const paper = token('--paper')
const raised = token('--paper-raised')
const sunken = token('--paper-sunken')

const checks = [
  ['正文 / 纸面', token('--ink'), paper],
  ['正文 / 卡片', token('--ink'), raised],
  ['次级文字 / 纸面', token('--ink-soft'), paper],
  ['次级文字 / 卡片', token('--ink-soft'), raised],
  ['次级文字 / 表头', token('--ink-soft'), sunken],
  ['徽章文字 / 卡片', token('--ink-soft'), raised],
  ['选中文字 / 选中底', token('--accent-strong'), token('--accent-soft')],
  ['危险文字 / 卡片', token('--danger'), raised],
  ['成功文字 / 卡片', token('--success'), raised],
  ['警告文字 / 卡片', token('--warning'), raised],
  ['警告徽章文字 / 警告底', token('--warning-strong'), token('--warning-soft')],
  ['信息文字 / 卡片', token('--info'), raised],
]

let failed = 0
for (const [label, foreground, background] of checks) {
  const value = ratio(foreground, background)
  const pass = value >= 4.5
  if (!pass) failed += 1
  console.log(`${pass ? 'PASS' : 'FAIL'}  ${value.toFixed(2)}:1  ${label}`)
}

const faint = ratio(token('--ink-faint'), paper)
console.log(`INFO  ${faint.toFixed(2)}:1  辅助文字 / 纸面（仅用于非正文元信息）`)

if (failed) {
  console.error(`对比度校验失败：${failed} 项低于 4.5:1`)
  process.exit(1)
}
console.log('对比度校验通过：正文、次级与徽章均 ≥ 4.5:1')
