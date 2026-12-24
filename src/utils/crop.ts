import type { CropDraft, CropOps, CropRect } from '@/types'

export const fullRect: CropRect = [0, 0, 1, 1]
export const previewLimit = 1024
export type Handle = 'n' | 's' | 'e' | 'w' | 'nw' | 'ne' | 'sw' | 'se' | 'move'
type Size = { width: number; height: number }

const clamp = (n: number, min: number, max: number) => Math.min(max, Math.max(min, n))

export function orientedSize(image: Size, rotate: number): Size {
  return rotate % 180
    ? { width: image.height, height: image.width }
    : { width: image.width, height: image.height }
}

// 画面宽高各自归一化到 1，正方形选框在这个坐标系里的宽高并不一定相等。
export function normalizedRatio(ratio: string, size: Size, original = size) {
  if (ratio === 'free') return null
  if (ratio === 'original') return (original.width * size.height) / (original.height * size.width)
  const [w, h] = ratio.split(':').map(Number)
  return (w / h) * (size.height / size.width)
}

export function fitRatio(rect: CropRect, ratio: string, size: Size, original = size): CropRect {
  const r = normalizedRatio(ratio, size, original)
  if (!r) return rect
  const w = Math.min(1, r)
  const h = Math.min(1, 1 / r)
  return [(1 - w) / 2, (1 - h) / 2, w, h]
}

// 分别对起点和尺寸取整，平移时不会因为两条边分别舍入而多出或丢失一列像素。
export function pixelRect([x, y, w, h]: CropRect, size: Size): CropRect {
  const width = Math.round(w * size.width)
  const height = Math.round(h * size.height)
  return [
    clamp(Math.round(x * size.width), 0, size.width - width),
    clamp(Math.round(y * size.height), 0, size.height - height),
    width, height,
  ]
}

// 先在上一次裁剪结果中按像素定位，再把左上角平移回整图。只向后端提交一个矩形。
export function composeCrop(draft: CropDraft, original: Size): CropOps {
  const [left, top, width, height] = pixelRect(draft.baseRect ?? fullRect, original)
  const [x, y, w, h] = pixelRect(draft.rect ?? fullRect, { width, height })
  const rect: CropRect | null = w === original.width && h === original.height
    ? null
    : [(left + x) / original.width, (top + y) / original.height, w / original.width, h / original.height]
  return { rect, ratio: 'free', rotate: draft.rotate, flipH: draft.flipH, flipV: draft.flipV }
}

function transformRects(crop: CropDraft, transform: (rect: CropRect) => CropRect) {
  if (crop.baseRect) crop.baseRect = transform(crop.baseRect)
  if (crop.rect) crop.rect = transform(crop.rect)
}

export function rotateSelection(crop: CropDraft, clockwise: boolean) {
  crop.rotate = (crop.rotate + (clockwise ? 90 : 270)) % 360
  // 后端先旋转再镜像，转 90° 时两个镜像轴也互换。
  const oldH = crop.flipH
  crop.flipH = crop.flipV
  crop.flipV = oldH
  transformRects(crop, ([x, y, w, h]) => clockwise ? [1 - y - h, x, h, w] : [y, 1 - x - w, h, w])
  if (crop.ratio.includes(':')) crop.ratio = crop.ratio.split(':').reverse().join(':')
}

export function flipSelection(crop: CropDraft, axis: 'flipH' | 'flipV') {
  crop[axis] = !crop[axis]
  transformRects(crop, ([x, y, w, h]) => axis === 'flipH' ? [1 - x - w, y, w, h] : [x, 1 - y - h, w, h])
}

// 后端会忽略任一边不足 8 像素的矩形。留出取整余量，并保证控制点可抓取。
export function minimumSize(image: Size, frame: Size, original = image): Size {
  const scale = Math.min(1, previewLimit / Math.max(original.width, original.height))
  return {
    width: Math.max(10 / (image.width * scale), 32 / frame.width),
    height: Math.max(10 / (image.height * scale), 32 / frame.height),
  }
}

export function dragRect(
  start: CropRect, handle: Handle, dx: number, dy: number,
  ratio: number | null, min: Size, frame: Size,
): CropRect {
  const [x, y, w, h] = start
  if (handle === 'move') return [clamp(x + dx, 0, 1 - w), clamp(y + dy, 0, 1 - h), w, h]

  // 拖角时对角固定，拖边时对边中点固定。
  const sx = handle.includes('w') ? -1 : handle.includes('e') ? 1 : 0
  const sy = handle.includes('n') ? -1 : handle.includes('s') ? 1 : 0
  const ax = x + w * (1 - sx) / 2
  const ay = y + h * (1 - sy) / 2
  const limit = (a: number, sign: number) => sign > 0 ? 1 - a : sign < 0 ? a : 2 * Math.min(a, 1 - a)
  const maxW = limit(ax, sx)
  const maxH = limit(ay, sy)
  let width = w + sx * dx
  let height = h + sy * dy
  if (ratio) {
    // 将鼠标位移投影到固定比例的对角线上，水平、竖直拖动都能缩放。
    if (sx && sy) {
      const a = frame.width ** 2
      const b = (frame.height / ratio) ** 2
      width = (a * width + b * height * ratio) / (a + b)
    } else if (!sx) {
      width = height * ratio
    }
    width = clamp(width, Math.min(w, Math.max(min.width, min.height * ratio)), Math.min(maxW, maxH * ratio))
    height = width / ratio
  } else {
    width = clamp(width, Math.min(w, min.width), maxW)
    height = clamp(height, Math.min(h, min.height), maxH)
  }
  return [ax - width * (1 - sx) / 2, ay - height * (1 - sy) / 2, width, height]
}
