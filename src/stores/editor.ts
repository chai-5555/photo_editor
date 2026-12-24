import { computed, nextTick, reactive, ref, watch } from 'vue'
import { defineStore } from 'pinia'
import { api, ApiError } from '@/api/client'
import type {
  CropDraft,
  CropOps,
  CurveChannel,
  CurvePoint,
  EditorOps,
  Histogram,
  ImageMeta,
  SampleImage,
  ToolId,
} from '@/types'
import { buildLut, lutToCssGradient, lutToTableValues } from '@/utils/curve'
import { histogramFrom, samplePixels } from '@/utils/histogram'
import { filterPresets, hslRanges, watermarkPositions } from '@/data/presets'
import { composeCrop, fullRect, orientedSize, pixelRect, previewLimit } from '@/utils/crop'

export const sampleImages: SampleImage[] = [
  { id: 'landscape-1', name: '海边栈道.jpg', src: '/samples/landscape-01.jpg' },
  { id: 'portrait-1', name: '人像.jpg', src: '/samples/portrait-01.jpg' },
  { id: 'group-1', name: '群像.jpg', src: '/samples/group-01.jpg' },
  { id: 'fog-1', name: '雾天道路.jpg', src: '/samples/fog-01.jpg' },
  { id: 'landscape-2', name: '沙滩.jpg', src: '/samples/landscape-02.jpg' },
]

const identityPoints = (): CurvePoint[] => [
  { x: 0, y: 0 },
  { x: 1, y: 1 },
]

function createDefaultOps(): EditorOps {
  const zero = () => Object.fromEntries(hslRanges.map((r) => [r.id, 0]))
  return {
    basic: {
      exposure: 0,
      brightness: 0,
      light: 0,
      contrast: 0,
      highlights: 0,
      shadows: 0,
      saturation: 0,
      vibrance: 0,
    },
    color: { temperature: 0, tint: 0, filterId: 'none', filterStrength: 70 },
    equalize: { enabled: false, strength: 45, clahe: false, clipLimit: 2 },
    detail: { sharpen: 0, denoise: 0, clarity: 0 },
    crop: { rect: null, ratio: 'free', rotate: 0, flipH: false, flipV: false },
    hsl: { range: 'orange', hue: zero(), saturation: zero(), luminance: zero() },
    portrait: { detected: false, smooth: 0, whiten: 0, slim: 0, showBox: true },
    text: { enabled: false, content: 'PhotoLab', size: 48, color: '#ffffff', opacity: 90, position: 'br' },
    advanced: {
      dehaze: 0,
      watermark: { enabled: false, text: 'PhotoLab · 数字信号与图像处理实践', opacity: 18, position: 'br' },
      faceBox: null,
    },
    curve: {
      channel: 'rgb',
      points: { rgb: identityPoints(), r: identityPoints(), g: identityPoints(), b: identityPoints() },
    },
  }
}

export const useEditorStore = defineStore('editor', () => {
  const tool = ref<ToolId>('adjust')
  const ops = reactive<EditorOps>(createDefaultOps())
  const image = ref<ImageMeta>({ src: '/samples/landscape-01.jpg', name: '海边栈道.jpg', width: 1260, height: 905 })
  const histogram = ref<Histogram | null>(null)
  const showOriginal = ref(false)
  const zoom = ref(1)
  // 草稿独立于 ops，拖动时不触发渲染请求和撤销记录。
  const cropDraft = ref<CropDraft | null>(null)
  // 预览只使用上一步确认的范围，当前选框留在浏览器中绘制。
  const previewCrop = computed<CropOps>(() => {
    const draft = cropDraft.value
    if (!draft) return ops.crop
    return { rect: draft.baseRect, ratio: 'free', rotate: draft.rotate, flipH: draft.flipH, flipV: draft.flipV }
  })
  const originalSize = computed(() => orientedSize(image.value, previewCrop.value.rotate))
  const cropSize = computed(() => {
    const [, , width, height] = pixelRect(previewCrop.value.rect ?? fullRect, originalSize.value)
    return { width, height }
  })
  const cropPixels = computed(() => pixelRect(cropDraft.value?.rect ?? fullRect, cropSize.value))
  const cropChanged = computed(() => !!cropDraft.value &&
    JSON.stringify(composeCrop(cropDraft.value, originalSize.value)) !== JSON.stringify(ops.crop))
  const canRestoreCrop = computed(() => !!(ops.crop.rect || ops.crop.rotate || ops.crop.flipH || ops.crop.flipV))
  const previewKey = computed(() => JSON.stringify(previewCrop.value))
  const exportOpen = ref(false)
  const detecting = ref(false)
  const toasts = ref<{ id: number; text: string }[]>([])

  /* ---------------- 后端渲染状态 ---------------- */
  type BackendStatus = 'idle' | 'uploading' | 'rendering' | 'ready' | 'error'

  const backend = reactive({
    enabled: true,
    status: 'idle' as BackendStatus,
    imageId: '',
    renderUrl: '',
    cropKey: '',
    width: 0,
    height: 0,
    timeMs: 0,
    fromCache: false,
    applied: [] as string[],
    error: '',
  })

  /** 后端已返回过结果：此时预览用后端渲染图，几何与点运算不再由 CSS 模拟 */
  const backendActive = computed(
    () => backend.enabled && backend.status !== 'error' && !!backend.renderUrl && backend.cropKey === previewKey.value,
  )

  const backendLabel = computed(() => {
    if (!backend.enabled) return '前端模拟'
    switch (backend.status) {
      case 'uploading':
        return '上传中…'
      case 'rendering':
        return '渲染中…'
      case 'ready':
        return `后端渲染 · ${Math.round(backend.timeMs)}ms${backend.fromCache ? ' · 缓存' : ''}`
      case 'error':
        return '后端离线 · 本地模拟'
      default:
        return '后端待命'
    }
  })

  /* ---------------- 历史记录（撤销 / 重做） ---------------- */
  const snapshots = ref<string[]>([JSON.stringify(ops)])
  const future = ref<string[]>([])
  let restoring = false
  let resetting = false
  let commitTimer: ReturnType<typeof setTimeout> | null = null

  function recordSnapshot() {
    if (commitTimer) clearTimeout(commitTimer)
    commitTimer = null
    const current = JSON.stringify(ops)
    if (current === snapshots.value[snapshots.value.length - 1]) return
    snapshots.value.push(current)
    if (snapshots.value.length > 80) snapshots.value.shift()
    future.value = []
  }

  watch(
    () => JSON.stringify(ops),
    () => {
      if (restoring || resetting) return
      if (commitTimer) clearTimeout(commitTimer)
      commitTimer = setTimeout(recordSnapshot, 350)
    },
  )

  function restore(snapshot: string) {
    cancelCrop()
    restoring = true
    Object.assign(ops, JSON.parse(snapshot))
    nextTick(() => {
      restoring = false
    })
  }

  function undo() {
    if (snapshots.value.length <= 1) return
    const current = snapshots.value.pop()
    if (current) future.value.push(current)
    restore(snapshots.value[snapshots.value.length - 1])
  }

  function redo() {
    const next = future.value.pop()
    if (!next) return
    snapshots.value.push(next)
    restore(next)
  }

  const canUndo = computed(() => snapshots.value.length > 1)
  const canRedo = computed(() => future.value.length > 0)

  /* ---------------- 色调曲线 → LUT ---------------- */
  const activeCurve = computed(() => ops.curve.points[ops.curve.channel])
  const lut = computed(() => buildLut(ops.curve.points.rgb, ops.basic.shadows, ops.basic.highlights))
  const lutTable = computed(() => lutToTableValues(lut.value, 32))
  const lutGradient = computed(() => lutToCssGradient(lut.value))

  const presetCss = computed(() => {
    const preset = filterPresets.find((p) => p.id === ops.color.filterId)
    if (!preset || preset.id === 'none') return ''
    return preset.css(ops.color.filterStrength / 100)
  })

  /* ---------------- 预览滤镜链 ---------------- */
  // 将先乘曝光、再加亮度、最后调对比度合并为一次线性变换，避免中途截断。
  function linearTone(clarity = 0) {
    const b = ops.basic
    const exposureGain = 2 ** (b.exposure / 100)
    const brightnessOffset = (b.brightness / 100) * 0.5
    const contrast = 1 + (b.contrast / 100) * 0.5 + (clarity / 100) * 0.18
    return {
      slope: exposureGain * contrast,
      intercept: (brightnessOffset - 0.5) * contrast + 0.5,
    }
  }

  const previewTone = computed(() => linearTone(ops.detail.clarity))
  const lightExponent = computed(() => 2 ** (-0.6 * ops.basic.light / 100))
  const previewFilter = computed(() => {
    const b = ops.basic
    const saturate = Math.max(0, 1 + b.saturation / 100 + (b.vibrance / 100) * 0.25)
    const list = [
      'url(#linearToneFilter)',
      `saturate(${saturate.toFixed(4)})`,
    ]
    if (presetCss.value) list.push(presetCss.value)
    if (ops.detail.sharpen > 0) list.push('url(#sharpenFilter)')
    if (ops.detail.denoise > 0) list.push(`blur(${((ops.detail.denoise / 100) * 1.1).toFixed(2)}px)`)
    if (ops.advanced.dehaze > 0) {
      const k = ops.advanced.dehaze / 100
      list.push(
        `contrast(${(1 + k * 0.45).toFixed(3)})`,
        `saturate(${(1 - k * 0.2).toFixed(3)})`,
        `brightness(${(1 - k * 0.1).toFixed(3)})`,
      )
    }
    list.push('url(#toneFilter)')
    return list.join(' ')
  })

  const sharpenSigma = computed(() => 0.6 + (ops.detail.sharpen / 100) * 1.5)
  const sharpenAmount = computed(() => (ops.detail.sharpen / 100) * 0.9)

  /**
   * 后端模式下所有效果都在像素管线里完成，浏览器不需要再叠加任何滤镜。
   * 保留这个 computed 是为了后端未连接时的降级路径。
   */
  const overlayFilter = computed(() => 'none')

  /* ---------------- 叠加层 ---------------- */
  const temperatureLayer = computed(() => {
    if (backendActive.value) return '' // 色温已由后端白平衡处理
    const t = ops.color.temperature / 100
    if (Math.abs(t) < 0.01) return ''
    const color = t > 0 ? `rgba(255,166,74,${(t * 0.3).toFixed(3)})` : `rgba(70,150,255,${(-t * 0.3).toFixed(3)})`
    return `background:${color};`
  })

  const tintLayer = computed(() => {
    if (backendActive.value) return ''
    const g = ops.color.tint / 100
    if (Math.abs(g) < 0.01) return ''
    const color = g > 0 ? `rgba(214,86,236,${(g * 0.22).toFixed(3)})` : `rgba(88,210,140,${(-g * 0.22).toFixed(3)})`
    return `background:${color};`
  })

  const watermarkStyle = computed(() => {
    const wm = ops.advanced.watermark
    const pos = watermarkPositions.find((p) => p.id === wm.position) ?? watermarkPositions[8]
    const v = pos.id[0]
    const h = pos.id[1]
    const vc = v === 't' ? 'top:14px;' : v === 'm' ? 'top:50%;transform:translateY(-50%);' : 'bottom:14px;'
    const hc = h === 'l' ? 'left:16px;' : h === 'c' ? 'left:50%;transform:translateX(-50%);' : 'right:16px;'
    const both = v === 'm' && h === 'c' ? 'transform:translate(-50%,-50%);' : ''
    return `opacity:${(wm.opacity / 100).toFixed(2)};${vc}${hc}${both}`
  })

  const textStyle = computed(() => {
    const t = ops.text
    const pos = watermarkPositions.find((p) => p.id === t.position) ?? watermarkPositions[8]
    const v = pos.id[0]
    const h = pos.id[1]
    const vc = v === 't' ? 'top:18px;' : v === 'm' ? 'top:50%;transform:translateY(-50%);' : 'bottom:18px;'
    const hc = h === 'l' ? 'left:20px;' : h === 'c' ? 'left:50%;transform:translateX(-50%);' : 'right:20px;'
    const both = v === 'm' && h === 'c' ? 'transform:translate(-50%,-50%);' : ''
    return `color:${t.color};opacity:${(t.opacity / 100).toFixed(2)};font-size:${t.size}px;${vc}${hc}${both}`
  })

  /* ---------------- 画幅与几何 ---------------- */
  const frameAspect = computed(() => {
    if (showOriginal.value) return image.value.width / image.value.height
    // 后端渲染模式：直接采用结果图的真实宽高比（已含旋转与裁剪）
    if (backendActive.value && backend.width && backend.height) {
      return backend.width / backend.height
    }
    return cropSize.value.width / cropSize.value.height
  })

  const faceLayerStyle = computed(() => {
    // 后端已接管美颜，浏览器不再叠加模糊层
    if (backendActive.value) return null
    const box = ops.advanced.faceBox
    const p = ops.portrait
    if (!box || !p.detected) return null
    const cx = (box.x + box.w / 2) * 100
    const cy = (box.y + box.h / 2) * 100
    const rx = (box.w / 2) * 100
    const ry = (box.h / 2) * 100
    const scaleX = 1 - (p.slim / 100) * 0.08
    const base = backendActive.value ? overlayFilter.value : previewFilter.value
    return {
      filter: `${base === 'none' ? '' : base} blur(${((p.smooth / 100) * 3.2).toFixed(2)}px) brightness(${(1 + (p.whiten / 100) * 0.12).toFixed(3)})`,
      clipPath: `ellipse(${rx}% ${ry}% at ${cx}% ${cy}%)`,
      transform: `scaleX(${scaleX.toFixed(4)})`,
      transformOrigin: `${cx}% ${cy}%`,
    }
  })

  const faceBoxStyle = computed(() => {
    const box = ops.advanced.faceBox
    if (!box) return null
    return {
      left: `${box.x * 100}%`,
      top: `${box.y * 100}%`,
      width: `${box.w * 100}%`,
      height: `${box.h * 100}%`,
    }
  })

  /* ---------------- 直方图 ---------------- */
  const toneFn = computed(() => {
    const { slope, intercept } = linearTone()
    const exponent = lightExponent.value
    const table = lut.value
    return (v: number) => {
      let t = (v / 255) * slope + intercept
      t = t < 0 ? 0 : t > 1 ? 1 : t
      return table[Math.round(t ** exponent * 255)]
    }
  })

  function refreshHistogramFrom(img: HTMLImageElement) {
    const data = samplePixels(img)
    if (!data) return
    histogram.value = histogramFrom(data, toneFn.value)
  }

  /* ---------------- 操作 ---------------- */
  function beginCrop() {
    if (cropDraft.value) return
    cropDraft.value = { ...ops.crop, baseRect: ops.crop.rect, rect: null, ratio: 'free' }
  }

  function cancelCrop() {
    cropDraft.value = null
  }

  function restoreFullImage() {
    recordSnapshot()
    cancelCrop()
    ops.crop = createDefaultOps().crop
    recordSnapshot()
    toast('已恢复完整原图，保留调色等其他调整')
  }

  function applyCrop() {
    const draft = cropDraft.value
    if (!draft) return
    const [, , width, height] = cropPixels.value
    const size = originalSize.value
    const full = width === size.width && height === size.height
    const scale = Math.min(1, previewLimit / Math.max(size.width, size.height))
    if (!full && Math.min(width, height) * scale < 8) {
      toast('选区太小，请放大裁剪框或更换比例')
      return
    }
    recordSnapshot()
    ops.crop = composeCrop(draft, size)
    cancelCrop()
    recordSnapshot()
  }

  function setTool(id: ToolId) {
    if (id !== 'crop' && cropDraft.value) {
      if (cropChanged.value) toast('已取消未确认的裁剪')
      cancelCrop()
    }
    tool.value = id
    if (id === 'crop') beginCrop()
  }

  function setImage(meta: ImageMeta) {
    const changed = image.value.src !== meta.src
    image.value = meta
    ops.advanced.faceBox = null
    ops.portrait.detected = false
    zoom.value = 1
    if (changed) {
      cancelCrop()
      ops.crop = createDefaultOps().crop
      // 不允许撤销把上一张图的选区带到新素材。
      if (commitTimer) clearTimeout(commitTimer)
      snapshots.value = [JSON.stringify(ops)]
      future.value = []
      if (tool.value === 'crop') beginCrop()
    }
  }

  /** 载入图片并探测真实尺寸（上传、切换素材都走这里） */
  function loadImage(src: string, name: string) {
    const probe = new Image()
    probe.onload = () => {
      setImage({ src, name, width: probe.naturalWidth, height: probe.naturalHeight })
    }
    probe.onerror = () => toast(`图片载入失败：${name}`)
    probe.src = src
  }

  function resetAll() {
    Object.assign(ops, createDefaultOps())
    cancelCrop()
    if (tool.value === 'crop') beginCrop()
    toast('已恢复全部参数')
  }

  function resetTool(id: ToolId) {
    const fresh = createDefaultOps()
    if (id === 'crop') {
      cropDraft.value = { ...fresh.crop, baseRect: null }
      toast('已重置构图草稿，确认后生效')
      return
    } else if (id === 'adjust') {
      Object.assign(ops.basic, fresh.basic)
      Object.assign(ops.equalize, fresh.equalize)
    } else {
      Object.assign(ops[id], fresh[id])
    }
    toast('已重置当前面板')
  }

  function switchCurveChannel(channel: CurveChannel) {
    ops.curve.channel = channel
  }

  function updateCurvePoints(points: CurvePoint[]) {
    ops.curve.points[ops.curve.channel] = points
  }

  async function detectFace() {
    if (detecting.value) return
    detecting.value = true
    try {
      const imageId = await ensureImageId()
      const result = await api.detectFaces({ imageId, maxSize: 640 })
      if (!result.faces.length) {
        ops.advanced.faceBox = null
        ops.portrait.detected = false
        toast(`未检测到人脸 · ${Math.round(result.timeMs)}ms`)
        return
      }
      const first = result.faces[0]
      ops.advanced.faceBox = { x: first.x, y: first.y, w: first.w, h: first.h }
      ops.portrait.detected = true
      ops.portrait.smooth = Math.max(ops.portrait.smooth, 45)
      ops.portrait.whiten = Math.max(ops.portrait.whiten, 20)
      toast(`检测到 ${result.faces.length} 张人脸 · ${Math.round(result.timeMs)}ms`)
    } catch (error) {
      if (error instanceof ApiError) {
        if (error.status === 401) return
        if (error.status >= 400 && error.status < 500) {
          toast(error.message)
          return
        }
      }
      // 后端不可用时退回占位框，保证界面演示不中断
      ops.advanced.faceBox = { x: 0.36, y: 0.1, w: 0.28, h: 0.3 }
      ops.portrait.detected = true
      ops.portrait.smooth = Math.max(ops.portrait.smooth, 45)
      ops.portrait.whiten = Math.max(ops.portrait.whiten, 20)
      toast('后端未连接，使用占位检测框')
    } finally {
      detecting.value = false
    }
  }

  function clearFace() {
    ops.advanced.faceBox = null
    ops.portrait.detected = false
  }

  /* ---------------- 提示 ---------------- */
  let toastId = 0
  function toast(text: string) {
    const id = ++toastId
    toasts.value.push({ id, text })
    setTimeout(() => {
      toasts.value = toasts.value.filter((t) => t.id !== id)
    }, 2400)
  }

  /* ---------------- 后端渲染调度 ---------------- */
  let uploadedFor = ''
  let renderToken = 0
  let renderTimer: ReturnType<typeof setTimeout> | null = null

  function plainOps(preview = false) {
    const crop = preview ? previewCrop.value : ops.crop
    return JSON.parse(JSON.stringify({ ...ops, crop }))
  }

  async function ensureImageId(): Promise<string> {
    if (backend.imageId && uploadedFor === image.value.src) return backend.imageId
    backend.status = 'uploading'
    const response = await fetch(image.value.src)
    if (!response.ok) throw new Error(`读取源图失败：HTTP ${response.status}`)
    const blob = await response.blob()
    const meta = await api.upload(blob, image.value.name || 'image.jpg')
    backend.imageId = meta.imageId
    uploadedFor = image.value.src
    return meta.imageId
  }

  async function requestRender() {
    if (!backend.enabled) return
    const token = ++renderToken
    try {
      const imageId = await ensureImageId()
      if (token !== renderToken) return
      backend.status = 'rendering'
      const key = previewKey.value
      const result = await api.render({ imageId, ops: plainOps(true), maxSize: previewLimit, quality: 82 })
      if (token !== renderToken) return
      backend.cropKey = key
      backend.renderUrl = result.url
      backend.width = result.width
      backend.height = result.height
      backend.timeMs = result.renderTimeMs
      backend.fromCache = result.fromCache
      backend.applied = result.appliedStages
      backend.error = ''
      backend.status = 'ready'

      const peak = Math.max(1, ...result.histogram.r, ...result.histogram.g, ...result.histogram.b)
      histogram.value = { ...result.histogram, peak }
    } catch (error) {
      if (token !== renderToken) return
      if (error instanceof ApiError) {
        if (error.status === 401) return
        if (error.status >= 400 && error.status < 500) {
          toast(error.message)
          if (backend.status === 'uploading' || backend.status === 'rendering') {
            backend.status = backend.renderUrl ? 'ready' : 'idle'
          }
          return
        }
      }
      backend.status = 'error'
      backend.error = error instanceof Error ? error.message : String(error)
      backend.renderUrl = ''
    }
  }

  function scheduleRender() {
    if (!backend.enabled) return
    if (renderTimer) clearTimeout(renderTimer)
    renderTimer = setTimeout(() => {
      void requestRender()
    }, 160)
  }

  /** 后端不可用时可手动切回前端模拟，演示不至于中断 */
  function toggleBackend() {
    backend.enabled = !backend.enabled
    if (backend.enabled) {
      void requestRender()
    } else {
      backend.status = 'idle'
      backend.renderUrl = ''
    }
  }

  async function exportProcessed(options: {
    format: string
    quality: number
    maxSize: number | null
  }): Promise<Blob> {
    const imageId = await ensureImageId()
    return api.exportImage({ imageId, ops: plainOps(), options })
  }

  watch(
    () => JSON.stringify({ ...ops, crop: previewCrop.value }),
    () => {
      if (!resetting) scheduleRender()
    },
  )

  watch(
    () => image.value.src,
    () => {
      if (resetting) return
      if (renderTimer) clearTimeout(renderTimer)
      backend.imageId = ''
      backend.renderUrl = ''
      backend.status = 'idle'
      uploadedFor = ''
      void requestRender()
    },
  )

  /** 清理当前用户的编辑器状态：切换账号 / 退出 / 会话失效时调用。 */
  function resetSession() {
    resetting = true
    restoring = false
    if (commitTimer) {
      clearTimeout(commitTimer)
      commitTimer = null
    }
    if (renderTimer) {
      clearTimeout(renderTimer)
      renderTimer = null
    }
    renderToken += 1
    uploadedFor = ''
    if (image.value.src.startsWith('blob:')) {
      URL.revokeObjectURL(image.value.src)
    }
    tool.value = 'adjust'
    cancelCrop()
    Object.assign(ops, createDefaultOps())
    image.value = {
      src: '/samples/landscape-01.jpg',
      name: '海边栈道.jpg',
      width: 1260,
      height: 905,
    }
    histogram.value = null
    showOriginal.value = false
    zoom.value = 1
    exportOpen.value = false
    detecting.value = false
    toasts.value = []
    snapshots.value = [JSON.stringify(ops)]
    future.value = []
    backend.enabled = true
    backend.status = 'idle'
    backend.imageId = ''
    backend.renderUrl = ''
    backend.width = 0
    backend.height = 0
    backend.timeMs = 0
    backend.fromCache = false
    backend.applied = []
    backend.error = ''
    void nextTick(() => {
      resetting = false
    })
  }

  function startSession() {
    resetSession()
    void requestRender()
  }


  return {
    tool,
    ops,
    image,
    histogram,
    showOriginal,
    zoom,
    exportOpen,
    detecting,
    toasts,
    canUndo,
    canRedo,
    backend,
    backendActive,
    backendLabel,
    toggleBackend,
    requestRender,
    exportProcessed,
    overlayFilter,
    activeCurve,
    lut,
    lutTable,
    lutGradient,
    previewTone,
    lightExponent,
    previewFilter,
    sharpenSigma,
    sharpenAmount,
    temperatureLayer,
    tintLayer,
    watermarkStyle,
    textStyle,
    frameAspect,
    previewCrop,
    cropDraft,
    originalSize,
    cropSize,
    cropPixels,
    cropChanged,
    beginCrop,
    cancelCrop,
    applyCrop,
    canRestoreCrop,
    restoreFullImage,
    faceLayerStyle,
    faceBoxStyle,
    setTool,
    setImage,
    loadImage,
    resetAll,
    resetTool,
    switchCurveChannel,
    updateCurvePoints,
    detectFace,
    clearFace,
    resetSession,
    startSession,
    undo,
    redo,
    restore,
    refreshHistogramFrom,
    toast,
    sampleImages,
  }
})
