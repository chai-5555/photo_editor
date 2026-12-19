import type { CropRect, NormalizedCropRect } from '@/types'

const RATIO_MAP: Record<string, number> = {
  '1:1': 1,
  '4:3': 4 / 3,
  '3:4': 3 / 4,
  '16:9': 16 / 9,
  '9:16': 9 / 16,
}

export function ratioValue(ratio: string): number | null {
  return RATIO_MAP[ratio] ?? null
}

const clamp01 = (value: number) => Math.min(1, Math.max(0, value))

/**
 * 把当前预览上的选区合成为原始图坐标的绝对裁剪矩形。
 * 顺序与后端一致：已有 rect → 比例中心裁剪（ratio）→ 选区。
 * sourceWidth/sourceHeight 为旋转后的有效源图尺寸。
 */
export function composeCropRect(
  current: NormalizedCropRect | null,
  ratio: string,
  sourceWidth: number,
  sourceHeight: number,
  selection: CropRect,
): NormalizedCropRect {
  const [cx, cy, cw, ch] = current ?? [0, 0, 1, 1]
  let bx = cx
  let by = cy
  let bw = cw
  let bh = ch

  const target = ratioValue(ratio)
  if (target && sourceWidth > 0 && sourceHeight > 0 && bw > 0 && bh > 0) {
    const aspect = (bw * sourceWidth) / (bh * sourceHeight)
    if (aspect > target + 1e-9) {
      const fw = target / aspect
      const nw = bw * fw
      bx += (bw - nw) / 2
      bw = nw
    } else if (aspect < target - 1e-9) {
      const fh = aspect / target
      const nh = bh * fh
      by += (bh - nh) / 2
      bh = nh
    }
  }

  const sx = clamp01(selection.x)
  const sy = clamp01(selection.y)
  const sw = Math.min(clamp01(selection.w), 1 - sx)
  const sh = Math.min(clamp01(selection.h), 1 - sy)
  const x = clamp01(bx + sx * bw)
  const y = clamp01(by + sy * bh)
  const w = Math.min(clamp01(sw * bw), 1 - x)
  const h = Math.min(clamp01(sh * bh), 1 - y)
  return [x, y, w, h]
}
