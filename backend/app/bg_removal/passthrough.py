import io

from PIL import Image, ImageOps


class PassthroughRemover:
    """Keeps the photo as is, converted to PNG. Useful for tests and dev."""

    name = "none"

    def remove(self, image_bytes: bytes) -> bytes:
        image = ImageOps.exif_transpose(Image.open(io.BytesIO(image_bytes))).convert("RGBA")
        out = io.BytesIO()
        image.save(out, format="PNG")
        return out.getvalue()
