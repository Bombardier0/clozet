"""Step runners, keyed by step kind.

A runner takes the step spec and the pipeline context, updates the context and
returns ``(status, note)``. Status is "ok" when a real model ran and "mocked"
when the step was simulated. Kinds with no runner yet are simulated by
:func:`mock_passthrough`, so a workflow can be described and run end to end
before every model is wired up.
"""

import io
import json
from collections.abc import Callable

from PIL import Image, ImageOps

from ..bg_removal import get_remover
from ..tagging import category_from_name, seasons_for_colour
from .context import PipelineContext
from .outfit import dressing, pose_generation, turnaround
from .spec import StepSpec

Runner = Callable[[StepSpec, PipelineContext], tuple[str, str]]


def mock_passthrough(step: StepSpec, ctx: PipelineContext) -> tuple[str, str]:
    return "mocked", f"simulated {step.kind} with {step.model}; image unchanged"


def background_removal(step: StepSpec, ctx: PipelineContext) -> tuple[str, str]:
    if step.engine == "mock":
        ctx.image = _to_png(ctx.image)
        return "mocked", "kept the photo as is"
    remover = get_remover(step.engine, step.model, json.dumps(step.params, sort_keys=True))
    ctx.image = remover.remove(ctx.image)
    return "ok", ""


def crop_to_content(step: StepSpec, ctx: PipelineContext) -> tuple[str, str]:
    """Trim transparent borders so garments fill their grid tile."""
    padding = int(step.params.get("padding", 12))
    image = Image.open(io.BytesIO(ctx.image)).convert("RGBA")
    bbox = image.getchannel("A").getbbox()
    if bbox and bbox != (0, 0, image.width, image.height):
        left, top, right, bottom = bbox
        image = image.crop(
            (
                max(left - padding, 0),
                max(top - padding, 0),
                min(right + padding, image.width),
                min(bottom + padding, image.height),
            )
        )
        ctx.image = _png_bytes(image)
        return "ok", f"cropped to {image.width}x{image.height}"
    return "ok", "nothing to crop"


def garment_analysis(step: StepSpec, ctx: PipelineContext) -> tuple[str, str]:
    """Describe the garment.

    The real step will send the cut-out to a vision LLM and get back the
    category and tags in every group of ``app.tagging.TAG_GROUPS`` (colour,
    season, material, occasion, style). The mock reads the dominant colour
    from the visible pixels, guesses seasons from it and the category from the
    file name, and leaves material, occasion and style for the owner.
    """
    if step.engine != "mock":
        raise NotImplementedError(f"garment_analysis has no {step.engine!r} engine yet")
    image = Image.open(io.BytesIO(ctx.image)).convert("RGBA")
    image.thumbnail((128, 128))
    pixels = [p[:3] for p in image.getdata() if p[3] > 128]
    if not pixels:
        return "mocked", "no visible pixels"
    r, g, b = (sum(c[i] for c in pixels) // len(pixels) for i in range(3))
    colour = _colour_name(r, g, b)
    category = category_from_name(ctx.inputs.get("filename"))
    ctx.attributes.update(
        {
            "colour_hex": f"#{r:02x}{g:02x}{b:02x}",
            "colour": colour,
            "category": category or "unknown",
            "tags": {"colour": [colour], "season": seasons_for_colour(r, g, b)},
        }
    )
    return "mocked", "colour and season from pixels, category from the file name"


def upscale(step: StepSpec, ctx: PipelineContext) -> tuple[str, str]:
    if step.engine == "pillow":
        min_edge = int(step.params.get("min_long_edge", 1024))
        image = Image.open(io.BytesIO(ctx.image))
        long_edge = max(image.size)
        if long_edge >= min_edge:
            return "ok", "already large enough"
        scale = min_edge / long_edge
        image = image.resize(
            (round(image.width * scale), round(image.height * scale)), Image.Resampling.LANCZOS
        )
        ctx.image = _png_bytes(image)
        return "ok", f"resized to {image.width}x{image.height}"
    if step.engine == "mock":
        return mock_passthrough(step, ctx)
    raise NotImplementedError(f"upscale has no {step.engine!r} engine yet")


RUNNERS: dict[str, Runner] = {
    "background_removal": background_removal,
    "dressing": dressing,
    "pose_generation": pose_generation,
    "turnaround": turnaround,
    "crop_to_content": crop_to_content,
    "garment_analysis": garment_analysis,
    "upscale": upscale,
}


def get_runner(kind: str) -> Runner:
    return RUNNERS.get(kind, mock_passthrough)


def _to_png(data: bytes) -> bytes:
    return _png_bytes(ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGBA"))


def _png_bytes(image: Image.Image) -> bytes:
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


_NAMED = {
    "black": (20, 20, 20),
    "white": (240, 240, 240),
    "grey": (128, 128, 128),
    "red": (190, 30, 40),
    "pink": (235, 150, 180),
    "orange": (235, 120, 30),
    "yellow": (225, 195, 50),
    "mustard": (200, 150, 40),
    "green": (50, 130, 60),
    "olive": (110, 110, 50),
    "blue": (40, 90, 190),
    "navy": (30, 40, 85),
    "purple": (110, 60, 150),
    "brown": (110, 70, 40),
    "beige": (215, 195, 160),
}


def _colour_name(r: int, g: int, b: int) -> str:
    return min(_NAMED, key=lambda n: sum((a - c) ** 2 for a, c in zip((r, g, b), _NAMED[n])))
