import type { CurvePoint, ToolId } from '@/types'

export interface ToolDef {
  id: ToolId
  label: string
  icon: string
  desc: string
  group: 'base' | 'plus'
}

export const tools: ToolDef[] = [
  { id: 'crop', label: '构图', icon: 'crop', desc: '比例 · 旋转 · 镜像', group: 'base' },
  { id: 'adjust', label: '调节', icon: 'sliders', desc: '光影与整体明暗', group: 'base' },
  { id: 'curve', label: '曲线', icon: 'activity', desc: '灰度映射 · 单调三次插值', group: 'base' },
  { id: 'hsl', label: 'HSL', icon: 'palette', desc: '分色相的色相 / 饱和度 / 明度', group: 'base' },
  { id: 'color', label: '色调', icon: 'droplet', desc: '色温 · 色调 · 预设滤镜', group: 'base' },
  { id: 'detail', label: '细节', icon: 'aperture', desc: '锐化 USM · 保边平滑', group: 'base' },
  { id: 'portrait', label: '人像', icon: 'smile', desc: '人脸检测 · 仅人脸区域美颜', group: 'plus' },
  { id: 'text', label: '文字', icon: 'type', desc: '文字图层与排版', group: 'plus' },
  { id: 'advanced', label: '高级', icon: 'sparkles', desc: '去雾 · 可见水印', group: 'plus' },
]

export interface FilterPreset {
  id: string
  label: string
  swatch: string
  css: (strength: number) => string
}

/** 演示用滤镜：真实版本由后端按 LUT 逐像素渲染 */
export const filterPresets: FilterPreset[] = [
  { id: 'none', label: '原图', swatch: 'linear-gradient(135deg,#3b4250,#22262e)', css: () => '' },
  {
    id: 'warm',
    label: '暖阳',
    swatch: 'linear-gradient(135deg,#ffb36b,#c8562f)',
    css: (s) => `sepia(${(0.28 * s).toFixed(3)}) saturate(${(1 + 0.15 * s).toFixed(3)}) brightness(${(1 + 0.03 * s).toFixed(3)})`,
  },
  {
    id: 'cold',
    label: '青蓝',
    swatch: 'linear-gradient(135deg,#7fd7ff,#2f6fb8)',
    css: (s) => `hue-rotate(${(-10 * s).toFixed(2)}deg) saturate(${(1 + 0.12 * s).toFixed(3)}) brightness(${(1 + 0.02 * s).toFixed(3)})`,
  },
  {
    id: 'film',
    label: '胶片',
    swatch: 'linear-gradient(135deg,#d8c39a,#6f5a41)',
    css: (s) => `sepia(${(0.18 * s).toFixed(3)}) contrast(${(1 - 0.08 * s).toFixed(3)}) saturate(${(1 - 0.12 * s).toFixed(3)})`,
  },
  {
    id: 'mono',
    label: '黑白',
    swatch: 'linear-gradient(135deg,#f2f2f2,#2a2a2a)',
    css: (s) => `grayscale(${Math.min(1, s).toFixed(3)}) contrast(${(1 + 0.12 * s).toFixed(3)})`,
  },
  {
    id: 'fade',
    label: '褪色',
    swatch: 'linear-gradient(135deg,#cfd6e4,#8b93a5)',
    css: (s) => `saturate(${(1 - 0.35 * s).toFixed(3)}) contrast(${(1 - 0.1 * s).toFixed(3)}) brightness(${(1 + 0.08 * s).toFixed(3)})`,
  },
  {
    id: 'vivid',
    label: '鲜艳',
    swatch: 'linear-gradient(135deg,#ff7ad9,#4fd1c5)',
    css: (s) => `saturate(${(1 + 0.55 * s).toFixed(3)}) contrast(${(1 + 0.08 * s).toFixed(3)})`,
  },
]

export interface CurvePreset {
  id: string
  label: string
  points: CurvePoint[]
}

export const curvePresets: CurvePreset[] = [
  { id: 'linear', label: '线性', points: [{ x: 0, y: 0 }, { x: 1, y: 1 }] },
  {
    id: 'soft',
    label: '柔光',
    points: [{ x: 0, y: 0 }, { x: 0.35, y: 0.42 }, { x: 0.7, y: 0.78 }, { x: 1, y: 1 }],
  },
  {
    id: 'film',
    label: '胶片',
    points: [{ x: 0, y: 0.07 }, { x: 0.3, y: 0.32 }, { x: 0.7, y: 0.74 }, { x: 1, y: 0.95 }],
  },
  {
    id: 'contrast',
    label: '强对比',
    points: [{ x: 0, y: 0 }, { x: 0.25, y: 0.12 }, { x: 0.75, y: 0.88 }, { x: 1, y: 1 }],
  },
  {
    id: 'fade',
    label: '褪色',
    points: [{ x: 0, y: 0.14 }, { x: 0.5, y: 0.53 }, { x: 1, y: 0.9 }],
  },
]

export interface HslRange {
  id: string
  label: string
  color: string
}

export const hslRanges: HslRange[] = [
  { id: 'red', label: '红', color: '#ff5a5a' },
  { id: 'orange', label: '橙', color: '#ff9a3c' },
  { id: 'yellow', label: '黄', color: '#ffd23c' },
  { id: 'green', label: '绿', color: '#4ade80' },
  { id: 'cyan', label: '青', color: '#22d3ee' },
  { id: 'blue', label: '蓝', color: '#5b8cff' },
  { id: 'purple', label: '紫', color: '#a78bfa' },
  { id: 'magenta', label: '品红', color: '#f472b6' },
]

export const watermarkPositions = [
  { id: 'tl', label: '左上' },
  { id: 'tc', label: '上中' },
  { id: 'tr', label: '右上' },
  { id: 'ml', label: '左中' },
  { id: 'mc', label: '居中' },
  { id: 'mr', label: '右中' },
  { id: 'bl', label: '左下' },
  { id: 'bc', label: '下中' },
  { id: 'br', label: '右下' },
]

export const cropRatios = [
  { id: 'free', label: '自由' },
  { id: 'original', label: '原图' },
  { id: '1:1', label: '1:1' },
  { id: '4:3', label: '4:3' },
  { id: '3:4', label: '3:4' },
  { id: '16:9', label: '16:9' },
  { id: '9:16', label: '9:16' },
]
