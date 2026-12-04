// @vitest-environment jsdom
import { describe, expect, it, vi, beforeEach } from 'vitest'

const get = vi.fn()

vi.mock('axios', () => ({
  default: {
    create: () => ({
      get,
      interceptors: {
        request: { use: vi.fn() },
        response: { use: vi.fn() },
      },
    }),
  },
}))

const { fetchBlob } = await import('../src/api/client.js')

describe('api client', () => {
  beforeEach(() => {
    get.mockReset()
  })

  it('returns blob content on success', async () => {
    const blob = new Blob(['ok'])
    get.mockResolvedValue({ data: blob })

    await expect(fetchBlob('/api/tables/1/export')).resolves.toBe(blob)
    expect(get).toHaveBeenCalledWith('/tables/1/export', expect.objectContaining({
      responseType: 'blob',
    }))
  })

  it('restores the JSON error body so callers can show the real reason', async () => {
    const error = {
      response: {
        status: 403,
        data: new Blob([JSON.stringify({ error: '没有导出权限' })], {
          type: 'application/json',
        }),
      },
    }
    get.mockRejectedValue(error)

    await expect(fetchBlob('/api/tables/1/export')).rejects.toBe(error)
    expect(error.response.data).toEqual({ error: '没有导出权限' })
  })
})
