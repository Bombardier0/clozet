"""Runners for the outfit preview workflow: pose a model, then dress it.

The workflow is run with the stock model's image for the chosen view as its
input image, and these inputs:

- ``stock_model``: the :class:`~app.stock_models.StockModel`
- ``view``: the :class:`~app.stock_models.View`
- ``layers``: list of ``{"garment_id", "category", "cutout_path"}``, from the
  innermost layer to the outermost

The mock engines stand in for the real models: the pose step keeps the stock
image and reads its garment anchor boxes, and the dressing step layers the
garment cut-outs into those boxes, the same way the live 2D preview in the app
does. Real engines (ComfyUI, an image API) take the same inputs.
"""

import io

from PIL import Image, ImageFilter

from ..stock_models import turn_angles, view_transform
from .context import PipelineContext
from .spec import StepSpec


def pose_generation(step: StepSpec, ctx: PipelineContext) -> tuple[str, str]:
    model = ctx.inputs.get("stock_model")
    view = ctx.inputs.get("view")
    if model is None or view is None:
        return "mocked", f"simulated pose with {step.model}; no model given, image unchanged"
    if step.engine != "mock":
        raise NotImplementedError(f"pose_generation has no {step.engine!r} engine yet")
    ctx.attributes["anchors"] = model.anchors(view.id)
    return "mocked", f"used the stock {view.label.lower()} image of {model.name}"


def dressing(step: StepSpec, ctx: PipelineContext) -> tuple[str, str]:
    layers = ctx.inputs.get("layers")
    view = ctx.inputs.get("view")
    anchors = ctx.attributes.get("anchors")
    if layers is None or view is None or anchors is None:
        return "mocked", f"simulated dressing with {step.model}; nothing to dress, image unchanged"
    if step.engine != "mock":
        raise NotImplementedError(f"dressing has no {step.engine!r} engine yet")
    base = Image.open(io.BytesIO(ctx.image)).convert("RGBA")
    for layer in layers:
        cutout = Image.open(layer["cutout_path"]).convert("RGBA")
        anchor = anchors.get(layer["category"]) or anchors["top"]
        place_garment(base, cutout, anchor, view.angle)
    out = io.BytesIO()
    base.save(out, format="PNG")
    ctx.image = out.getvalue()
    return "mocked", f"layered {len(layers)} cut-outs in 2D"


def turnaround(step: StepSpec, ctx: PipelineContext) -> tuple[str, str]:
    """Turn the dressed model all the way round, as a sequence of frames.

    Extra inputs: ``turn_image`` (angle -> image bytes of the bare stock model
    at that angle). Params: ``frames`` (how many angles, default 24).

    A real engine (an orbit video model or a multi-view model in ComfyUI)
    would take the dressed front image in ``ctx.image`` and return frames. The
    mock redraws the stock model at each angle and layers the cut-outs on it in
    2D, squeezed and mirrored for the angle. The result goes to ``ctx.frames``
    as ``(angle, png bytes)`` pairs; ``ctx.image`` stays the front view.
    """
    model = ctx.inputs.get("stock_model")
    layers = ctx.inputs.get("layers")
    turn_image = ctx.inputs.get("turn_image")
    if model is None or layers is None or turn_image is None:
        return "mocked", f"simulated turnaround with {step.model}; nothing to turn"
    if step.engine != "mock":
        raise NotImplementedError(f"turnaround has no {step.engine!r} engine yet")
    cutouts = [
        (layer["category"], Image.open(layer["cutout_path"]).convert("RGBA")) for layer in layers
    ]
    angles = turn_angles(step.params.get("frames", 24))
    ctx.frames = []
    for angle in angles:
        base = Image.open(io.BytesIO(turn_image(angle))).convert("RGBA")
        anchors = model.anchors_at(angle)
        for category, cutout in cutouts:
            place_garment(base, cutout, anchors.get(category) or anchors["top"], angle)
        out = io.BytesIO()
        base.save(out, format="PNG")
        ctx.frames.append((angle, out.getvalue()))
    step_deg = 360 // len(angles)
    return "mocked", f"{len(angles)} frames every {step_deg} degrees, cut-outs layered in 2D"


def place_garment(base: Image.Image, cutout: Image.Image, anchor: dict, angle: float) -> None:
    """Fit ``cutout`` into ``anchor`` on ``base``, as the 2D preview in the app does.

    The garment is scaled to fit the box (keeping its proportions), squeezed
    and mirrored for the view angle, centred horizontally and pinned to the
    top of the box, or to the bottom for shoes.
    """
    W, H = base.size
    t = view_transform(angle)
    box_w, box_h = anchor["w"] * W, anchor["h"] * H
    scale = min(box_w / t["scale_x"] / cutout.width, box_h / cutout.height)
    w = max(1, round(cutout.width * scale * t["scale_x"]))
    h = max(1, round(cutout.height * scale))
    g = cutout.resize((w, h), Image.Resampling.LANCZOS)
    if t["mirror"]:
        g = g.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    x = round(anchor["x"] * W + (box_w - w) / 2)
    y_top = anchor["y"] * H
    y = round(y_top + box_h - h if anchor.get("align") == "bottom" else y_top)

    shadow = Image.new("RGBA", g.size, (0, 0, 0, 0))
    shadow.putalpha(g.getchannel("A").point(lambda a: round(a * 0.18)))
    base.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(6)), (x, y + 4))
    base.alpha_composite(g, (x, y))
