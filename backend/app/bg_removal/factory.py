import json
from functools import lru_cache

from ..config import get_settings
from .base import BackgroundRemovalError, BackgroundRemover


@lru_cache
def get_remover(engine: str, model: str, params_json: str = "{}") -> BackgroundRemover:
    """Build (once) the remover for a workflow step's engine and model."""
    params = json.loads(params_json)
    if engine == "rembg":
        from .rembg_remover import RembgRemover

        return RembgRemover(model=model)
    if engine == "comfyui":
        from .comfyui_remover import ComfyUIRemover

        settings = get_settings()
        return ComfyUIRemover(
            base_url=params.get("url", settings.comfyui_url),
            workflow_path=params.get("workflow", ""),
            input_node=str(params.get("input_node", "")),
            output_node=str(params.get("output_node", "")),
            timeout=float(params.get("timeout", settings.comfyui_timeout)),
        )
    if engine == "none":
        from .passthrough import PassthroughRemover

        return PassthroughRemover()
    raise BackgroundRemovalError(f"Unknown background removal engine: {engine!r}")
