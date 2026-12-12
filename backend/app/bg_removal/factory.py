from functools import lru_cache

from ..config import get_settings
from .base import BackgroundRemovalError, BackgroundRemover


@lru_cache
def get_remover() -> BackgroundRemover:
    settings = get_settings()
    kind = settings.bg_remover
    if kind == "rembg":
        from .rembg_remover import RembgRemover

        return RembgRemover(model=settings.rembg_model)
    if kind == "comfyui":
        from .comfyui_remover import ComfyUIRemover

        return ComfyUIRemover(
            base_url=settings.comfyui_url,
            workflow_path=settings.comfyui_workflow,
            input_node=settings.comfyui_input_node,
            output_node=settings.comfyui_output_node,
            timeout=settings.comfyui_timeout,
        )
    if kind == "none":
        from .passthrough import PassthroughRemover

        return PassthroughRemover()
    raise BackgroundRemovalError(f"Unknown CLOZET_BG_REMOVER: {kind!r}")
