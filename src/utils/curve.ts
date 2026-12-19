import type { CurvePoint } from '@/types'

const clamp01 = (v: number) => (v < 0 ? 0 : v > 1 ? 1 : v)

/**
 * 单调三次 Hermite 插值（Fritsch–Carlson）。
 * 相比普通样条，它保证曲线在控制点之间不会“过冲”，
 * 这样由曲线生成的 LUT 单调、不出现伪影——这是曲线工具的核心。
 */
export function buildInterpolator(points: CurvePoint[]): (x: number) => number {
  const pts = points
    .map((p) => ({ x: clamp01(p.x), y: clamp01(p.y) }))
    .sort((a, b) => a.x - b.x)

  if (pts.length < 2) return (x) => clamp01(x)
  if (pts[0].x > 0) pts.unshift({ x: 0, y: pts[0].y })
  if (pts[pts.length - 1].x < 1) pts.push({ x: 1, y: pts[pts.length - 1].y })

  const n = pts.length
  if (n === 2) {
    const [a, b] = pts
    const k = b.x - a.x
    return (x) => (k === 0 ? b.y : a.y + (b.y - a.y) * ((clamp01(x) - a.x) / k))
  }

  const d: number[] = []
  for (let i = 0; i < n - 1; i++) {
    const dx = pts[i + 1].x - pts[i].x
    d.push(dx === 0 ? 0 : (pts[i + 1].y - pts[i].y) / dx)
  }

  const m: number[] = new Array(n).fill(0)
  m[0] = d[0]
  m[n - 1] = d[n - 2]
  for (let i = 1; i < n - 1; i++) {
    m[i] = d[i - 1] * d[i] <= 0 ? 0 : (d[i - 1] + d[i]) / 2
  }

  // Fritsch–Carlson 单调性约束
  for (let i = 0; i < n - 1; i++) {
    if (d[i] === 0) {
      m[i] = 0
      m[i + 1] = 0
      continue
    }
    const a = m[i] / d[i]
    const b = m[i + 1] / d[i]
    const s = a * a + b * b
    if (s > 9) {
      const t = 3 / Math.sqrt(s)
      m[i] = t * a * d[i]
      m[i + 1] = t * b * d[i]
    }
  }

  return (x) => {
    const v = clamp01(x)
    if (v <= pts[0].x) return pts[0].y
    if (v >= pts[n - 1].x) return pts[n - 1].y
    let i = 0
    while (i < n - 2 && v > pts[i + 1].x) i++
    const h = pts[i + 1].x - pts[i].x
    if (h === 0) return pts[i + 1].y
    const t = (v - pts[i].x) / h
    const t2 = t * t
    const t3 = t2 * t
    const h00 = 2 * t3 - 3 * t2 + 1
    const h10 = t3 - 2 * t2 + t
    const h01 = -2 * t3 + 3 * t2
    const h11 = t3 - t2
    return h00 * pts[i].y + h10 * h * m[i] + h01 * pts[i + 1].y + h11 * h * m[i + 1]
  }
}

/** 曲线 + 阴影/高光 → 256 项查找表 */
export function buildLut(
  points: CurvePoint[],
  shadows = 0,
  highlights = 0,
  light = 0,
): Uint8ClampedArray {
  const f = buildInterpolator(points)
  const lut = new Uint8ClampedArray(256)
  const l = Math.max(-100, Math.min(100, light))
  const gamma = Math.pow(2, (l / 100) * 0.7)
  for (let i = 0; i < 256; i++) {
    const t = i / 255
    let v = f(t)
    if (light) {
      v = Math.pow(Math.min(1, Math.max(0, v)), 1 / gamma)
    }
    v += (shadows / 100) * 0.22 * Math.pow(1 - t, 2)
    v += (highlights / 100) * 0.22 * Math.pow(t, 2)
    lut[i] = Math.round(Math.min(1, Math.max(0, v)) * 255)
  }
  return lut
}

/** 供 SVG feComponentTransfer 使用的采样表 */
export function lutToTableValues(lut: Uint8ClampedArray, samples = 32): string {
  const out: string[] = []
  for (let i = 0; i < samples; i++) {
    const idx = Math.round((i / (samples - 1)) * 255)
    out.push((lut[idx] / 255).toFixed(4))
  }
  return out.join(' ')
}

/** 供“映射前/映射后”色带预览使用的 CSS 渐变 */
export function lutToCssGradient(lut: Uint8ClampedArray, steps = 24): string {
  const stops: string[] = []
  for (let i = 0; i < steps; i++) {
    const idx = Math.round((i / (steps - 1)) * 255)
    const v = lut[idx]
    stops.push(`rgb(${v} ${v} ${v}) ${((i / (steps - 1)) * 100).toFixed(1)}%`)
  }
  return `linear-gradient(90deg, ${stops.join(', ')})`
}

export function curvePointsToLut(points: CurvePoint[]): Uint8ClampedArray {
  return buildLut(points)
}
