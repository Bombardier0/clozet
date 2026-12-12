from typing import Protocol, runtime_checkable


class BackgroundRemovalError(RuntimeError):
    """Raised when a remover cannot produce a cut-out."""


@runtime_checkable
class BackgroundRemover(Protocol):
    name: str

    def remove(self, image_bytes: bytes) -> bytes:
        """Return a PNG (RGBA) of the garment with its background removed."""
        ...
