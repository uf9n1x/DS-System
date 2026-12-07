import { computed, ref } from 'vue'

// 模块级脏标记单例：路由守卫在 Pinia 安装前执行，因此不能依赖 store
const dirtyKeys = ref(new Set())
const listeners = new Set()

// 有未保存内容时的统一确认文案
export const DIRTY_MESSAGE = '有未保存的修改，确定离开？'

/**
 * 通知所有订阅者脏状态发生变化。
 *
 * @returns {void}
 */
function notify() {
  listeners.forEach((listener) => {
    try {
      listener()
    } catch {
      // 单个订阅者异常不能影响其余订阅者
    }
  })
}

/**
 * 判断是否存在任意脏状态。
 *
 * @returns {boolean} 有任一组件处于脏状态时返回 true
 */
export function isAnyDirty() {
  return dirtyKeys.value.size > 0
}

/**
 * 订阅脏状态变化，返回取消订阅函数。
 *
 * @param {Function} listener 状态变化回调
 * @returns {Function} 取消订阅
 */
export function onDirtyChange(listener) {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

/**
 * 为一个编辑区域创建脏标记控制器。
 *
 * 生命周期：进入编辑态调用 register()，内容变化调用 markDirty()，
 * 保存成功调用 markClean()，取消编辑或组件卸载调用 unregister()。
 *
 * @param {string} key 编辑区域的唯一标识
 * @returns {object} 脏标记控制器
 */
export function useDirtyGuard(key) {
  const registered = ref(false)
  const dirty = ref(false)

  /**
   * 把当前 key 的脏状态同步到全局集合。
   *
   * @param {boolean} value 是否脏
   * @returns {void}
   */
  function syncDirty(value) {
    if (value) {
      dirtyKeys.value.add(key)
    } else {
      dirtyKeys.value.delete(key)
    }
    // 触发 Set 的响应式更新，供 computed 重新求值
    dirtyKeys.value = new Set(dirtyKeys.value)
    notify()
  }

  /**
   * 设置脏状态；未注册的编辑区域不参与全局拦截。
   *
   * @param {boolean} value 是否脏
   * @returns {void}
   */
  function setDirty(value) {
    const next = Boolean(value)
    if (next === dirty.value) return
    dirty.value = next
    if (!registered.value) return
    syncDirty(next)
  }

  return {
    key,
    dirty: computed(() => dirty.value),
    isDirty: () => dirty.value,
    /**
     * 进入编辑态：注册 key，初始为干净。
     *
     * @returns {void}
     */
    register() {
      dirty.value = false
      syncDirty(false)
      registered.value = true
    },
    /**
     * 内容发生变化：标记为脏。
     *
     * @returns {void}
     */
    markDirty() {
      setDirty(true)
    },
    /**
     * 保存成功：清除脏标记。
     *
     * @returns {void}
     */
    markClean() {
      setDirty(false)
    },
    /**
     * 取消编辑或组件卸载：注销 key。
     *
     * @returns {void}
     */
    unregister() {
      setDirty(false)
      registered.value = false
      syncDirty(false)
    },
  }
}
