/**
 * 后端接口封装。
 * 开发期由 Vite 代理 /api → http://127.0.0.1:8000，生产环境同源部署。
 */

import type { CropRect, FaceBox, FacePoint } from '@/types'

const BASE = (import.meta.env.VITE_API_BASE as string | undefined) ?? '/api/v1'

export interface ApiHistogram {
  r: number[]
  g: number[]
  b: number[]
}

export interface AuthUser {
  id: number
  username: string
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
  faceBoxes: FaceBox[]
  faceViewport: CropRect | null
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

export interface FaceDetectResult {
  faces: FaceBox[]
  landmarks: FacePoint[][]
  backend: string
  available: boolean
  imageSize: [number, number]
  timeMs: number
}

export class ApiError extends Error {
  status: number
  code: string

  constructor(message: string, status: number, code = 'ERROR') {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
  }
}

let unauthorizedHandler: (() => void) | null = null

export function setUnauthorizedHandler(handler: (() => void) | null): void {
  unauthorizedHandler = handler
}

function toApiError(status: number, body: unknown): ApiError {
  let code = 'ERROR'
  let message = `HTTP ${status}`
  if (body && typeof body === 'object') {
    const record = body as Record<string, unknown>
    const detail = record.detail
    if (detail && typeof detail === 'object' && !Array.isArray(detail)) {
      const inner = detail as Record<string, unknown>
      if (typeof inner.code === 'string') code = inner.code
      if (typeof inner.message === 'string') message = inner.message
    }
    if (typeof record.code === 'string') code = record.code
    if (typeof record.message === 'string') message = record.message
    if (Array.isArray(detail)) {
      const first = detail[0] as Record<string, unknown> | undefined
      if (first && typeof first.msg === 'string') message = first.msg
    }
  }
  return new ApiError(message, status, code)
}

async function readError(response: Response): Promise<ApiError> {
  let body: unknown = null
  try {
    body = await response.json()
  } catch {
    /* 非 JSON 错误体，保留状态码 */
  }
  return toApiError(response.status, body)
}

function handleUnauthorized(path: string, status: number): void {
  if (status === 401 && !path.startsWith('/auth/')) {
    unauthorizedHandler?.()
  }
}

async function jsonFetch<T>(path: string, init?: RequestInit, timeoutMs = 15000): Promise<T> {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), timeoutMs)
  try {
    const response = await fetch(BASE + path, {
      credentials: 'same-origin',
      ...init,
      signal: controller.signal,
    })
    if (!response.ok) {
      handleUnauthorized(path, response.status)
      throw await readError(response)
    }
    if (response.status === 204) {
      return undefined as T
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

  me() {
    return jsonFetch<AuthUser>('/auth/me', undefined, 5000)
  },

  register(username: string, password: string) {
    return jsonFetch<AuthUser>(
      '/auth/register',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, password }),
      },
      20000,
    )
  },

  login(username: string, password: string) {
    return jsonFetch<AuthUser>(
      '/auth/login',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, password }),
      },
      20000,
    )
  },

  logout() {
    return jsonFetch<void>('/auth/logout', { method: 'POST' }, 5000)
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
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    })
    if (!response.ok) {
      handleUnauthorized('/export', response.status)
      throw await readError(response)
    }
    return await response.blob()
  },
}

export type { Histogram as LocalHistogram } from '@/types'
