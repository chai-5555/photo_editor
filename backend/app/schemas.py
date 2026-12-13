"""接口契约：与前端 src/types/index.ts 一一对应。

约定：
- 前端可能多传字段（color / detail / hsl ...），这里一律 extra="ignore"，不报 422；
- 参数统一 int ∈ [-100, 100]，由各阶段映射到物理量。
"""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


def _identity_points() -> list["CurvePoint"]:
    return [CurvePoint(x=0.0, y=0.0), CurvePoint(x=1.0, y=1.0)]


class CropOps(BaseModel):
    model_config = ConfigDict(extra="ignore")

    rect: list[float] | None = Field(default=None, description="归一化裁剪框 [x, y, w, h]")
    ratio: str = "free"
    rotate: int = 0
    flipH: bool = False
    flipV: bool = False


class BasicOps(BaseModel):
    model_config = ConfigDict(extra="ignore")

    exposure: int = 0
    brightness: int = 0
    contrast: int = 0
    highlights: int = 0
    shadows: int = 0
    saturation: int = 0
    vibrance: int = 0


class CurvePoint(BaseModel):
    x: float = Field(ge=0.0, le=1.0)
    y: float = Field(ge=0.0, le=1.0)


class CurveOps(BaseModel):
    model_config = ConfigDict(extra="ignore")

    channel: str = "rgb"
    points: dict[str, list[CurvePoint]] = Field(default_factory=dict)


class EqualizeOps(BaseModel):
    model_config = ConfigDict(extra="ignore")

    enabled: bool = False
    strength: int = 0
    clahe: bool = False
    clipLimit: float = 2.0


class ColorOps(BaseModel):
    model_config = ConfigDict(extra="ignore")

    temperature: int = 0
    tint: int = 0
    filterId: str = "none"
    filterStrength: int = 70


class HslOps(BaseModel):
    model_config = ConfigDict(extra="ignore")

    range: str = "red"
    hue: dict[str, int] = Field(default_factory=dict)
    saturation: dict[str, int] = Field(default_factory=dict)
    luminance: dict[str, int] = Field(default_factory=dict)


class DetailOps(BaseModel):
    model_config = ConfigDict(extra="ignore")

    sharpen: int = 0
    denoise: int = 0
    clarity: int = 0


class Ops(BaseModel):
    model_config = ConfigDict(extra="ignore")

    crop: CropOps = Field(default_factory=CropOps)
    equalize: EqualizeOps = Field(default_factory=EqualizeOps)
    basic: BasicOps = Field(default_factory=BasicOps)
    curve: CurveOps = Field(default_factory=CurveOps)
    color: ColorOps = Field(default_factory=ColorOps)
    hsl: HslOps = Field(default_factory=HslOps)
    detail: DetailOps = Field(default_factory=DetailOps)


class RenderRequest(BaseModel):
    imageId: str
    ops: Ops = Field(default_factory=Ops)
    maxSize: int = 1024
    quality: int = 82


class ExportOptions(BaseModel):
    model_config = ConfigDict(extra="ignore")

    format: str = "jpeg"
    quality: int = 92
    maxSize: int | None = None


class ExportRequest(BaseModel):
    imageId: str
    ops: Ops = Field(default_factory=Ops)
    options: ExportOptions = Field(default_factory=ExportOptions)


class ImageResponse(BaseModel):
    imageId: str
    width: int
    height: int
    format: str
    bytes: int
    expiresAt: str


class RenderResponse(BaseModel):
    renderId: str
    url: str
    width: int
    height: int
    histogram: dict[str, Any]
    renderTimeMs: float
    fromCache: bool
    appliedStages: list[str]
