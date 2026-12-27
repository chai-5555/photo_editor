export type ToolId =
  | 'crop'
  | 'adjust'
  | 'curve'
  | 'hsl'
  | 'color'
  | 'detail'
  | 'portrait'
  | 'text'
  | 'advanced'

export type CurveChannel = 'rgb' | 'r' | 'g' | 'b'

export interface CurvePoint {
  x: number
  y: number
}

export interface BasicOps {
  exposure: number
  brightness: number
  light: number
  contrast: number
  highlights: number
  shadows: number
  saturation: number
}

export interface ColorOps {
  temperature: number
  tint: number
  filterId: string
  filterStrength: number
}

export interface EqualizeOps {
  enabled: boolean
  strength: number
  clahe: boolean
  clipLimit: number
}

export interface DetailOps {
  sharpen: number
  denoise: number
  clarity: number
}

/** 归一化矩形，依次为左、上、宽、高。 */
export type CropRect = [number, number, number, number]

export interface CropOps {
  rect: CropRect | null
  ratio: string
  rotate: number
  flipH: boolean
  flipV: boolean
}

/** baseRect 相对旋转、镜像后的整图，草稿 rect 相对 baseRect。 */
export interface CropDraft extends CropOps {
  baseRect: CropRect | null
}

export interface HslOps {
  range: string
  hue: Record<string, number>
  saturation: Record<string, number>
  luminance: Record<string, number>
}

export interface PortraitOps {
  /** 原图上的归一化检测框，构图变化后由后端统一映射。 */
  faces: FaceBox[]
  smooth: number
  whiten: number
  slim: number
}

export interface TextOps {
  enabled: boolean
  content: string
  size: number
  color: string
  opacity: number
  position: string
}

export interface WatermarkOps {
  enabled: boolean
  text: string
  opacity: number
  position: string
}

export type FacePoint = [x: number, y: number]

export interface FaceBox {
  x: number
  y: number
  w: number
  h: number
  /** 按面部外缘排列的归一化坐标，供预览描边和美颜掩膜共用。 */
  outline?: FacePoint[]
}

export interface AdvancedOps {
  dehaze: number
  watermark: WatermarkOps
}

export interface CurveOps {
  channel: CurveChannel
  points: Record<CurveChannel, CurvePoint[]>
}

export interface EditorOps {
  basic: BasicOps
  color: ColorOps
  detail: DetailOps
  crop: CropOps
  equalize: EqualizeOps
  hsl: HslOps
  portrait: PortraitOps
  text: TextOps
  advanced: AdvancedOps
  curve: CurveOps
}

export interface SampleImage {
  id: string
  name: string
  src: string
}

export interface ImageMeta {
  src: string
  name: string
  width: number
  height: number
}

export interface Histogram {
  r: number[]
  g: number[]
  b: number[]
  peak: number
}
