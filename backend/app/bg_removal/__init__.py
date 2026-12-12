"""Swappable background removal.

Every remover implements :class:`BackgroundRemover`: it takes the raw bytes of a
photo and returns PNG bytes with a transparent background. Pick one with the
``CLOZET_BG_REMOVER`` environment variable.
"""

from .base import BackgroundRemover, BackgroundRemovalError
from .factory import get_remover

__all__ = ["BackgroundRemover", "BackgroundRemovalError", "get_remover"]
