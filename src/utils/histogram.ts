import type { Histogram } from '@/types'

/** 从图片生成降采样副本，用于统计直方图（等价于后端预览图上的统计） */
export function samplePixels(img: HTMLImageElement, maxWidth = 320): ImageData | null {
  if (!img.naturalWidth || !img.naturalHeight) return null
  const ratio = Math.min(1, maxWidth / img.naturalWidth)
  const w = Math.max(1, Math.round(img.naturalWidth * ratio))
  const h = Math.max(1, Math.round(img.naturalHeight * ratio))
  const canvas = document.createElement('canvas')
  canvas.width = w
  canvas.height = h
  const ctx = canvas.getContext('2d', { willReadFrequently: true })
  if (!ctx) return null
  ctx.drawImage(img, 0, 0, w, h)
  try {
    return ctx.getImageData(0, 0, w, h)
  } catch {
    return null
  }
}

export function histogramFrom(data: ImageData, tone: (v: number) => number): Histogram {
  const r = new Array<number>(256).fill(0)
  const g = new Array<number>(256).fill(0)
  const b = new Array<number>(256).fill(0)
  const px = data.data
  const cached = new Int16Array(256).fill(-1)

  for (let i = 0; i < px.length; i += 4) {
    for (let c = 0; c < 3; c++) {
      const v = px[i + c]
      let m = cached[v]
      if (m < 0) {
        m = tone(v)
        cached[v] = m
      }
      if (c === 0) r[m]++
      else if (c === 1) g[m]++
      else b[m]++
    }
  }

  let peak = 1
  for (let i = 0; i < 256; i++) {
    if (r[i] > peak) peak = r[i]
    if (g[i] > peak) peak = g[i]
    if (b[i] > peak) peak = b[i]
  }
  return { r, g, b, peak }
}
