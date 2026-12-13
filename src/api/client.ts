/**
 * 后端接口封装。
 * 开发期由 Vite 代理 /api → http://127.0.0.1:8000，生产环境同源部署。
 */

const BASE = (import.meta.env.VITE_API_BASE as string | undefined) ?? '/api/v1'

export interface ApiHistogram {
  r: number[]
  g: number[]
  b: number[]
}

export interface UploadResult {
  imageId: string
  width: number
  height: number
  format: string
  bytes: number
  expiresAt: string
}

export interface RenderResult {
  renderId: string
  url: string
  width: number
  height: number
  histogram: ApiHistogram
  renderTimeMs: number
  fromCache: boolean
  appliedStages: string[]
}

export interface RenderPayload {
  imageId: string
  ops: unknown
  maxSize?: number
  quality?: number
}

export interface ExportPayload {
  imageId: string
  ops: unknown
  options: { format: string; quality: number; maxSize: number | null }
}

export interface FaceBox {
  x: number
  y: number
  w: number
  h: number
  score: number
}

export interface FaceDetectResult {
  faces: FaceBox[]
  backend: string
  available: boolean
  imageSize: [number, number]
  timeMs: number
}

async function jsonFetch<T>(path: string, init?: RequestInit, timeoutMs = 15000): Promise<T> {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), timeoutMs)
  try {
    const response = await fetch(BASE + path, { ...init, signal: controller.signal })
    if (!response.ok) {
      let message = `HTTP ${response.status}`
      try {
        const body = await response.json()
        message = body.message || body.detail?.message || message
      } catch {
        /* 非 JSON 错误体，保留状态码 */
      }
      throw new Error(message)
    }
    return (await response.json()) as T
  } finally {
    clearTimeout(timer)
  }
}

export const api = {
  health() {
    return jsonFetch<{ status: string; version: string; stages: string[] }>('/health', undefined, 3000)
  },

  upload(blob: Blob, filename: string) {
    const form = new FormData()
    form.append('file', blob, filename)
    return jsonFetch<UploadResult>('/images', { method: 'POST', body: form }, 30000)
  },

  render(payload: RenderPayload) {
    return jsonFetch<RenderResult>(
      '/render',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      },
      20000,
    )
  },

  detectFaces(payload: { imageId: string; maxSize?: number }) {
    return jsonFetch<FaceDetectResult>(
      '/faces/detect',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      },
      30000,
    )
  },

  async exportImage(payload: ExportPayload): Promise<Blob> {
    const response = await fetch(BASE + '/export', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    })
    if (!response.ok) {
      throw new Error(`导出失败：HTTP ${response.status}`)
    }
    return await response.blob()
  },
}

export type { Histogram as LocalHistogram } from '@/types'
