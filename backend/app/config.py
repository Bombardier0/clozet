from functools import lru_cache
from pathlib import Path
import os


class Settings:
    """Runtime settings, read from environment variables."""

    def __init__(self) -> None:
        self.data_dir = Path(os.getenv("CLOZET_DATA_DIR", "./data")).resolve()
        self.database_url = os.getenv(
            "CLOZET_DATABASE_URL", f"sqlite:///{self.data_dir / 'clozet.db'}"
        )
        # Which background remover to use: "rembg", "comfyui" or "none".
        self.bg_remover = os.getenv("CLOZET_BG_REMOVER", "rembg").lower()
        self.rembg_model = os.getenv("CLOZET_REMBG_MODEL", "u2net")
        # ComfyUI settings (only used when CLOZET_BG_REMOVER=comfyui).
        self.comfyui_url = os.getenv("CLOZET_COMFYUI_URL", "http://host.docker.internal:8188")
        self.comfyui_workflow = os.getenv("CLOZET_COMFYUI_WORKFLOW", "")
        self.comfyui_input_node = os.getenv("CLOZET_COMFYUI_INPUT_NODE", "")
        self.comfyui_output_node = os.getenv("CLOZET_COMFYUI_OUTPUT_NODE", "")
        self.comfyui_timeout = float(os.getenv("CLOZET_COMFYUI_TIMEOUT", "120"))
        self.max_upload_mb = int(os.getenv("CLOZET_MAX_UPLOAD_MB", "15"))
        self.cors_origins = [
            o.strip()
            for o in os.getenv("CLOZET_CORS_ORIGINS", "http://localhost:5173").split(",")
            if o.strip()
        ]

    @property
    def originals_dir(self) -> Path:
        return self.data_dir / "media" / "originals"

    @property
    def cutouts_dir(self) -> Path:
        return self.data_dir / "media" / "cutouts"

    @property
    def media_dir(self) -> Path:
        return self.data_dir / "media"


@lru_cache
def get_settings() -> Settings:
    return Settings()
