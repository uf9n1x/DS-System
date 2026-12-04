import { nextTick, watch } from 'vue'

const FOCUSABLE = [
  'a[href]',
  'button:not([disabled])',
  'textarea:not([disabled])',
  'input:not([disabled])',
  'select:not([disabled])',
  '[tabindex]:not([tabindex="-1"])',
].join(',')

/**
 * 弹层焦点管理：打开时聚焦首个可交互元素，Tab 在弹层内循环，
 * ESC 关闭，关闭后把焦点还给触发元素。
 *
 * @param {import('vue').Ref<HTMLElement|null>} containerRef 弹层根元素
 * @param {import('vue').Ref<boolean>|(() => boolean)} isOpen 是否打开
 * @param {() => void} onClose 关闭回调
 * @returns {void}
 */
export function useFocusTrap(containerRef, isOpen, onClose) {
  let previous = null

  // 收集当前可见的可交互元素
  function focusables() {
    if (!containerRef.value) return []
    return Array.from(containerRef.value.querySelectorAll(FOCUSABLE))
  }

  // 处理 ESC 与 Tab 循环
  function onKeydown(event) {
    if (event.key === 'Escape') {
      event.preventDefault()
      onClose()
      return
    }
    if (event.key !== 'Tab') return
    const items = focusables()
    if (!items.length) return
    const first = items[0]
    const last = items[items.length - 1]
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault()
      last.focus()
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault()
      first.focus()
    }
  }

  watch(
    typeof isOpen === 'function' ? isOpen : () => Boolean(isOpen.value),
    async (open) => {
      if (open) {
        previous = document.activeElement
        let root = null
        for (let attempt = 0; attempt < 4 && !root; attempt += 1) {
          await nextTick()
          root = containerRef.value
        }
        if (!root) return
        root.addEventListener('keydown', onKeydown)
        const preferred = root.querySelector('[data-autofocus]') || focusables()[0]
        preferred?.focus()
      } else {
        containerRef.value?.removeEventListener('keydown', onKeydown)
        if (previous?.isConnected) previous.focus()
        previous = null
      }
    },
    { immediate: true, flush: 'post' }
  )
}
