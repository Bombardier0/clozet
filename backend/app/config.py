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
        # Workflows (blocks of steps) live as YAML files in this folder.
        self.workflows_dir = Path(
            os.getenv("CLOZET_WORKFLOWS_DIR", Path(__file__).resolve().parent.parent / "workflows")
        )
        # The workflow every uploaded photo goes through.
        self.ingest_workflow = os.getenv("CLOZET_INGEST_WORKFLOW", "ingest")
        # The workflow that dresses a stock model in an outfit.
        self.outfit_workflow = os.getenv("CLOZET_OUTFIT_WORKFLOW", "outfit_preview")
        # The workflow that turns a dressed model all the way round.
        self.turnaround_workflow = os.getenv("CLOZET_TURNAROUND_WORKFLOW", "turnaround")
        # ComfyUI server, for steps whose engine is "comfyui".
        self.comfyui_url = os.getenv("CLOZET_COMFYUI_URL", "http://host.docker.internal:8188")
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
    def stock_models_dir(self) -> Path:
        return self.data_dir / "media" / "models"

    @property
    def renders_dir(self) -> Path:
        return self.data_dir / "media" / "renders"

    @property
    def posts_dir(self) -> Path:
        return self.data_dir / "media" / "posts"

    @property
    def media_dir(self) -> Path:
        return self.data_dir / "media"


@lru_cache
def get_settings() -> Settings:
    return Settings()
