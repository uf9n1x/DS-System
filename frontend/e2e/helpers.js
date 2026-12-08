/**
 * 用键盘替换 contenteditable 编辑器的全文。
 *
 * Playwright 的 fill() 只支持 input/textarea，对 contenteditable 会直接抛错，
 * 因此需要先聚焦、全选、删除，再逐字键入。
 *
 * @param {import('@playwright/test').Locator} editor 编辑器定位器
 * @param {string} text 要写入的纯文本或 Markdown
 * @returns {Promise<void>}
 */
export async function typeIntoEditor(editor, text) {
  await editor.click()
  await editor.press(process.platform === 'darwin' ? 'Meta+A' : 'Control+A')
  await editor.press('Backspace')
  await editor.type(text)
}
