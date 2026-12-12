"""Library of stock models the user can dress.

Each model has one image per view (front, sides, back). Real photography or
generated renders can replace the placeholder images later: only ``image_path``
and the anchor boxes need to stay in sync.

Views are defined by a turn angle in degrees (0 = facing the camera, 180 = back),
not by a fixed list, so a smooth 3D turn can add any angle later without
changing the API. ``view_transform`` says how a flat front-facing garment
cut-out is squeezed and mirrored at a given angle; the 2D preview in the app
and the mock dressing step both use it.

Placeholder images are flat mannequin silhouettes drawn with Pillow on first
start and cached in the media folder.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image, ImageDraw

# Bump to regenerate cached placeholder images after changing the drawing code.
PLACEHOLDER_VERSION = 1

CANVAS_W, CANVAS_H = 600, 1200
_SS = 2  # supersampling factor for smooth edges

CATEGORIES = ["top", "bottom", "dress", "outerwear", "shoes", "accessory"]

# Default stacking order, from closest to the body to outermost.
CATEGORY_LAYER = {
    "shoes": 0,
    "bottom": 1,
    "dress": 2,
    "top": 3,
    "outerwear": 4,
    "accessory": 5,
}


@dataclass(frozen=True)
class View:
    id: str
    label: str
    angle: int


VIEWS = [
    View("front", "Front", 0),
    View("left", "Left side", 90),
    View("back", "Back", 180),
    View("right", "Right side", 270),
]
VIEWS_BY_ID = {v.id: v for v in VIEWS}

# Minimum horizontal squeeze at a pure side view.
SIDE_DEPTH = 0.55


def view_transform(angle: float) -> dict:
    """How a front-facing garment looks at ``angle``: horizontal scale and mirror."""
    c = math.cos(math.radians(angle))
    return {"scale_x": round(max(abs(c), SIDE_DEPTH), 4), "mirror": c < -1e-6}


@dataclass(frozen=True)
class Build:
    """Body proportions in canvas pixels (canvas is 600 x 1200)."""

    shoulder: int  # half width at the shoulders
    waist: int  # half width at the waist
    hip: int  # half width at the hips


@dataclass(frozen=True)
class StockModel:
    id: str
    name: str
    description: str
    skin: tuple[int, int, int]
    hair: tuple[int, int, int]
    hair_style: str  # "long", "short" or "bun"
    build: Build
    tags: list[str] = field(default_factory=list)

    def image_name(self, view_id: str) -> str:
        return f"{self.id}-{view_id}-v{PLACEHOLDER_VERSION}.png"

    def turn_image_name(self, angle: int) -> str:
        return f"{self.id}-turn{angle % 360:03d}-v{PLACEHOLDER_VERSION}.png"

    def anchors(self, view_id: str) -> dict[str, dict]:
        return self.anchors_at(VIEWS_BY_ID[view_id].angle)

    def anchors_at(self, angle: float) -> dict[str, dict]:
        """Where each garment category sits at a turn angle, as boxes in 0..1 image coordinates.

        ``align`` says how a garment is placed inside its box after it is
        scaled to fit: pinned to the top (clothes hang from the shoulders or
        waist) or to the bottom (shoes stand on the floor).
        """
        b = self.build
        sx = view_transform(angle)["scale_x"]
        cx = CANVAS_W / 2

        def box(half_w: float, y0: float, y1: float, align: str = "top") -> dict:
            hw = half_w * sx
            return {
                "x": round((cx - hw) / CANVAS_W, 4),
                "y": round(y0 / CANVAS_H, 4),
                "w": round(2 * hw / CANVAS_W, 4),
                "h": round((y1 - y0) / CANVAS_H, 4),
                "align": align,
            }

        return {
            "top": box(b.shoulder + 38, 200, 640),
            "outerwear": box(b.shoulder + 52, 192, 720),
            "dress": box(b.shoulder + 44, 200, 930),
            "bottom": box(b.hip + 40, 455, 1115),
            "shoes": box(b.hip - 4, 1060, 1178, align="bottom"),
            "accessory": box(95, 40, 250),
        }

    def to_dict(self, base_url: str) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "tags": self.tags,
            "aspect_ratio": CANVAS_W / CANVAS_H,
            "views": [
                {
                    "id": v.id,
                    "label": v.label,
                    "angle": v.angle,
                    "image_url": f"{base_url}/{self.image_name(v.id)}",
                    "transform": view_transform(v.angle),
                    "anchors": self.anchors(v.id),
                }
                for v in VIEWS
            ],
        }


STOCK_MODELS = [
    StockModel(
        id="ava",
        name="Ava",
        description="Slim build, long dark hair",
        skin=(232, 196, 170),
        hair=(52, 38, 32),
        hair_style="long",
        build=Build(shoulder=100, waist=66, hip=100),
        tags=["slim"],
    ),
    StockModel(
        id="noor",
        name="Noor",
        description="Curvy build, hair in a bun",
        skin=(176, 124, 92),
        hair=(28, 22, 20),
        hair_style="bun",
        build=Build(shoulder=106, waist=80, hip=118),
        tags=["curvy"],
    ),
    StockModel(
        id="kai",
        name="Kai",
        description="Athletic build, short hair",
        skin=(120, 80, 58),
        hair=(20, 16, 14),
        hair_style="short",
        build=Build(shoulder=122, waist=84, hip=100),
        tags=["athletic"],
    ),
    StockModel(
        id="sam",
        name="Sam",
        description="Average build, short light hair",
        skin=(244, 214, 192),
        hair=(196, 150, 92),
        hair_style="short",
        build=Build(shoulder=110, waist=82, hip=104),
        tags=["average"],
    ),
]
STOCK_MODELS_BY_ID = {m.id: m for m in STOCK_MODELS}


# --- Placeholder drawing -------------------------------------------------------


def _shade(rgb: tuple[int, int, int], f: float) -> tuple[int, int, int]:
    return tuple(max(0, min(255, round(c * f))) for c in rgb)  # type: ignore[return-value]


def draw_placeholder(model: StockModel, view_id: str) -> Image.Image:
    """Draw a flat mannequin silhouette for one view."""
    return draw_at_angle(model, VIEWS_BY_ID[view_id].angle)


def draw_at_angle(model: StockModel, angle: float) -> Image.Image:
    """Draw a flat mannequin silhouette turned by ``angle`` degrees.

    Any angle works: the body is squeezed by the view transform, and the
    drawing switches between the front, side and back looks at the
    45 degree marks. Crude, but enough to see a turn.
    """
    c = math.cos(math.radians(angle))
    sx = view_transform(angle)["scale_x"]
    side = abs(c) < math.cos(math.radians(45)) - 1e-6
    back = not side and c < 0
    # 1 = facing the viewer's right (nose points right), -1 = left.
    facing = 1 if math.sin(math.radians(angle)) > 0 else -1

    W, H = CANVAS_W * _SS, CANVAS_H * _SS
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    s = _SS
    cx = W / 2
    b = model.build
    skin = model.skin
    skin_dark = _shade(skin, 0.88)
    hair = model.hair

    def X(dx: float) -> float:  # horizontal offset from centre, squeezed in side views
        return cx + dx * sx * s

    def Y(y: float) -> float:
        return y * s

    def poly(points: list[tuple[float, float]], fill) -> None:
        d.polygon([(X(px), Y(py)) for px, py in points], fill=fill)

    def ellipse(dx: float, y: float, rx: float, ry: float, fill, squeeze: bool = True) -> None:
        k = sx if squeeze else 1.0
        d.ellipse(
            [cx + (dx * sx - rx * k) * s, Y(y - ry), cx + (dx * sx + rx * k) * s, Y(y + ry)],
            fill=fill,
        )

    # Hair behind the head (long hair falls over the back).
    if model.hair_style == "long" and not back:
        poly([(-58, 110), (58, 110), (66, 330), (-66, 330)], hair)

    # Arms. In side views only the near arm shows, drawn after the torso.
    def arm(sign: int, fill) -> None:
        sh = b.shoulder
        poly(
            [
                (sign * (sh - 18), 225),
                (sign * (sh + 14), 238),
                (sign * (sh + 34), 590),
                (sign * (sh + 8), 592),
                (sign * (sh - 22), 300),
            ],
            fill,
        )
        ellipse(sign * (sh + 21), 612, 17, 24, fill, squeeze=False)

    if not side:
        arm(-1, skin_dark)
        arm(1, skin_dark)

    # Legs.
    gap = 10
    for sign in (-1, 1):
        if side and sign == -facing:
            fill = skin_dark
        else:
            fill = skin
        poly(
            [
                (sign * gap, 600),
                (sign * b.hip, 570),
                (sign * (b.hip - 30), 860),
                (sign * (b.hip - 44), 1100),
                (sign * (gap + 14), 1100),
                (sign * (gap + 6), 860),
            ],
            fill,
        )
        # Feet: point towards the viewer, or sideways in profile.
        fx = sign * (b.hip - 44 + gap + 14) / 2
        if side:
            ellipse(fx, 1128, 24, 18, fill, squeeze=False)
            d.ellipse(
                [X(fx) + facing * 4 * s - 34 * s, Y(1112), X(fx) + facing * 4 * s + 34 * s, Y(1146)],
                fill=fill,
            )
        else:
            ellipse(fx, 1124, 30, 22, fill)

    # Torso: shoulders -> waist -> hips.
    poly(
        [
            (-(b.shoulder - 12), 212),
            (b.shoulder - 12, 212),
            (b.shoulder, 240),
            (b.waist, 470),
            (b.hip, 570),
            (b.hip - 6, 612),
            (-(b.hip - 6), 612),
            (-b.hip, 570),
            (-b.waist, 470),
            (-b.shoulder, 240),
        ],
        skin,
    )

    # Neck and head.
    poly([(-20, 160), (20, 160), (24, 218), (-24, 218)], skin_dark)
    ellipse(0, 118, 46, 60, skin, squeeze=False)
    if side:
        # Nose hint so you can tell which way the model faces.
        nx = cx + facing * 44 * s
        d.polygon([(nx, Y(108)), (nx + facing * 12 * s, Y(132)), (nx, Y(138))], fill=skin)

    # Hair on the head.
    head_box = [cx - 48 * s, Y(56), cx + 48 * s, Y(150)]
    if back:
        d.ellipse([cx - 48 * s, Y(56), cx + 48 * s, Y(176)], fill=hair)
        if model.hair_style == "long":
            poly([(-58, 110), (58, 110), (66, 330), (-66, 330)], hair)
    elif side:
        back = -facing
        d.chord(head_box, start=180, end=360, fill=hair)
        d.ellipse([cx + back * 46 * s - 30 * s, Y(70), cx + back * 46 * s + 22 * s, Y(160)], fill=hair)
    else:
        d.chord(head_box, start=180, end=360, fill=hair)
    if model.hair_style == "bun":
        bx = cx if not side else cx - facing * 40 * s
        d.ellipse([bx - 26 * s, Y(36), bx + 26 * s, Y(84)], fill=hair)
    if model.hair_style == "long" and side:
        back = -facing
        d.polygon(
            [
                (cx + back * 20 * s, Y(90)),
                (cx + back * 60 * s, Y(100)),
                (cx + back * 58 * s, Y(320)),
                (cx + back * 22 * s, Y(300)),
            ],
            fill=hair,
        )

    if side:
        # Near arm hangs over the middle of the torso.
        poly([(-16, 226), (16, 226), (22, 592), (-6, 594)], skin_dark)
        ellipse(8, 614, 17, 24, skin_dark, squeeze=False)

    return img.resize((CANVAS_W, CANVAS_H), Image.LANCZOS)


def ensure_placeholders(directory: Path) -> None:
    """Write any missing placeholder images to ``directory``."""
    directory.mkdir(parents=True, exist_ok=True)
    for model in STOCK_MODELS:
        for view in VIEWS:
            path = directory / model.image_name(view.id)
            if not path.exists():
                draw_placeholder(model, view.id).save(path, format="PNG", optimize=True)


def turn_angles(frames: int) -> list[int]:
    """``frames`` evenly spaced whole-degree angles for a full turn, starting at the front."""
    frames = max(4, min(int(frames), 72))
    return [round(i * 360 / frames) % 360 for i in range(frames)]


def turn_image_path(directory: Path, model: StockModel, angle: int) -> Path:
    """Placeholder image of ``model`` at any angle, drawn on first use and cached."""
    path = directory / model.turn_image_name(angle)
    if not path.exists():
        directory.mkdir(parents=True, exist_ok=True)
        draw_at_angle(model, angle).save(path, format="PNG", optimize=True)
    return path


def image_path(directory: Path, model: StockModel, view_id: str) -> Path:
    path = directory / model.image_name(view_id)
    if not path.exists():
        ensure_placeholders(directory)
    return path
