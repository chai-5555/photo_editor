"""水印与文字：用 Pillow 把文字画进像素。

关键点：字号按图像长边缩放，保证 1024px 预览与全分辨率导出的相对大小一致；
水印透明度按落点背景亮度自适应，亮背景上更淡。
"""

from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

LUMA = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)

FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\simsun.ttc",
    # Linux 容器：文泉驿正黑（支持中文），必须排在 DejaVu 之前——DejaVu 没有中文字形
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]


@lru_cache(maxsize=16)
def load_font(size: int) -> ImageFont.FreeTypeFont:
    for candidate in FONT_CANDIDATES:
        if Path(candidate).exists():
            try:
                return ImageFont.truetype(candidate, max(8, int(size)))
            except OSError:
                continue
    return ImageFont.load_default()


def _to_pil(img: np.ndarray) -> Image.Image:
    return Image.fromarray((np.clip(img, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8))


def _from_pil(image: Image.Image) -> np.ndarray:
    return (np.asarray(image.convert("RGB")).astype(np.float32) / 255.0).astype(np.float32)


def _text_size(draw: ImageDraw.ImageDraw, text: str, font) -> tuple[int, int, int, int]:
    left, top, right, bottom = draw.textbbox((0, 0), text, font=font)
    return right - left, bottom - top, left, top


def _anchor(position: str, text_w: int, text_h: int, width: int, height: int, margin: int):
    vertical = position[:1] if position else "b"
    horizontal = position[1:2] if len(position) > 1 else "r"
    if position == "mc":
        vertical, horizontal = "m", "c"
    elif position in ("tl", "tc", "tr", "ml", "bl", "bc", "br"):
        vertical, horizontal = position[0], position[1]

    x = margin if horizontal == "l" else (width - text_w - margin if horizontal == "r" else (width - text_w) // 2)
    y = margin if vertical == "t" else (height - text_h - margin if vertical == "b" else (height - text_h) // 2)
    return int(x), int(y)


def _local_luma(img: np.ndarray, x: int, y: int, w: int, h: int) -> float:
    height, width = img.shape[:2]
    patch = img[max(0, y) : min(height, y + max(1, h)), max(0, x) : min(width, x + max(1, w))]
    if patch.size == 0:
        return 0.5
    return float((patch @ LUMA).mean())


def _parse_color(value: str) -> tuple[int, int, int]:
    text = str(value or "#ffffff").strip().lstrip("#")
    if len(text) == 3:
        text = "".join(ch * 2 for ch in text)
    if len(text) != 6:
        return (255, 255, 255)
    try:
        return tuple(int(text[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
    except ValueError:
        return (255, 255, 255)


def apply_overlay(img: np.ndarray, ops) -> np.ndarray:
    watermark = ops.advanced.watermark
    text = ops.text
    if not watermark.enabled and not text.enabled:
        return img

    height, width = img.shape[:2]
    long_edge = max(height, width)
    margin = int(round(long_edge * 0.015))

    # 在透明图层上绘制，再按 alpha 混合回浮点图，
    # 这样 alpha 为 0 的像素逐位不变（不会因为整体转 8bit 而引入量化误差）
    layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)

    # ---- 可见水印：亮背景自动降低透明度 ----
    if watermark.enabled and watermark.text.strip():
        size = max(12, int(round(long_edge * 0.022)))
        font = load_font(size)
        text_w, text_h, offset_x, offset_y = _text_size(draw, watermark.text, font)
        x, y = _anchor(watermark.position, text_w, text_h, width, height, margin)
        luma = _local_luma(img, x, y, text_w, text_h)
        alpha0 = max(0.05, min(0.9, watermark.opacity / 100.0))
        alpha = int(round(255 * max(0.04, alpha0 * (1.0 - 0.6 * luma))))
        draw.text((x - offset_x, y - offset_y), watermark.text, font=font, fill=(255, 255, 255, alpha))

    # ---- 文字图层：字号随长边缩放，保证与预览一致 ----
    if text.enabled and text.content.strip():
        scale = long_edge / 1024.0
        font = load_font(max(8, int(round(text.size * scale))))
        text_w, text_h, offset_x, offset_y = _text_size(draw, text.content, font)
        x, y = _anchor(text.position, text_w, text_h, width, height, margin)
        red, green, blue = _parse_color(text.color)
        alpha = int(round(255 * max(0.05, min(1.0, text.opacity / 100.0))))
        # 描边：先画一圈深色，再画主体，保证浅色背景上也看得清
        for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
            draw.text(
                (x - offset_x + dx, y - offset_y + dy),
                text.content,
                font=font,
                fill=(0, 0, 0, int(alpha * 0.45)),
            )
        draw.text((x - offset_x, y - offset_y), text.content, font=font, fill=(red, green, blue, alpha))

    painted = np.asarray(layer).astype(np.float32) / 255.0
    alpha_map = painted[..., 3:4]
    if float(alpha_map.max()) <= 0.0:
        return img

    blended = img * (1.0 - alpha_map) + painted[..., :3] * alpha_map
    return np.clip(blended, 0.0, 1.0).astype(np.float32)
