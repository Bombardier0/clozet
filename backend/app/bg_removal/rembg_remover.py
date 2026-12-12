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
        cutout = _crop_to_content(cutout)
        out = io.BytesIO()
        cutout.save(out, format="PNG")
        return out.getvalue()


def _crop_to_content(image: Image.Image, padding: int = 12) -> Image.Image:
    """Trim transparent borders so garments fill their grid tile."""
    bbox = image.getchannel("A").getbbox()
    if not bbox:
        return image
    left, top, right, bottom = bbox
    return image.crop(
        (
            max(left - padding, 0),
            max(top - padding, 0),
            min(right + padding, image.width),
            min(bottom + padding, image.height),
        )
    )
