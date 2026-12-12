import io

from PIL import Image, ImageOps

from .base import BackgroundRemovalError


class RembgRemover:
    """Local background removal with rembg (U2-Net family, runs on CPU)."""

    name = "rembg"

    def __init__(self, model: str = "u2net") -> None:
        try:
            from rembg import new_session
        except ImportError as exc:  # pragma: no cover - depends on install
            raise BackgroundRemovalError(
                "rembg is not installed; install requirements-rembg.txt "
                "or set CLOZET_BG_REMOVER=none"
            ) from exc
        self._session = new_session(model)

    def remove(self, image_bytes: bytes) -> bytes:
        from rembg import remove

        image = ImageOps.exif_transpose(Image.open(io.BytesIO(image_bytes))).convert("RGB")
        cutout = remove(image, session=self._session, post_process_mask=True)
        out = io.BytesIO()
        cutout.save(out, format="PNG")
        return out.getvalue()

