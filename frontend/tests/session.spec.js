// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { startSessionWatch } from '../src/composables/useSessionWatch'
import client from '../src/api/client'

describe('session watch', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    setActivePinia(createPinia())
    localStorage.clear()
  })

  afterEach(() => {
    vi.useRealTimers()
    vi.restoreAllMocks()
  })

  it('does nothing when not logged in', async () => {
    const spy = vi.spyOn(client, 'get')
    const stop = startSessionWatch({ interval: 1000 })
    await vi.advanceTimersByTimeAsync(3000)
    expect(spy).not.toHaveBeenCalled()
    stop()
  })

  it('pings /auth/me while logged in', async () => {
    localStorage.setItem('token', 'token')
    const spy = vi.spyOn(client, 'get').mockResolvedValue({ data: { user: {} } })
    const stop = startSessionWatch({ interval: 1000 })
    await vi.advanceTimersByTimeAsync(2100)
    expect(spy).toHaveBeenCalledWith('/auth/me')
    stop()
  })

  it('stops pinging after stop', async () => {
    localStorage.setItem('token', 'token')
    const spy = vi.spyOn(client, 'get').mockResolvedValue({ data: { user: {} } })
    const stop = startSessionWatch({ interval: 1000 })
    stop()
    await vi.advanceTimersByTimeAsync(5000)
    expect(spy).not.toHaveBeenCalled()
  })
})
