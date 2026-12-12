"""Shared bits for workflows that dress a stock model."""

from fastapi import HTTPException
from fastapi.concurrency import run_in_threadpool
from sqlmodel import Session

from .config import get_settings
from .models import Garment, User
from .pipeline import PipelineResult, WorkflowSpec, run_workflow
from .stock_models import STOCK_MODELS_BY_ID, VIEWS_BY_ID, image_path


def garment_layers(session: Session, garment_ids: list[str], user: User) -> list[dict]:
    """The user's garments as workflow layers, innermost first."""
    settings = get_settings()
    layers = []
    for gid in garment_ids:
        garment = session.get(Garment, gid)
        if garment is None or garment.owner_id != user.id:
            raise HTTPException(400, f"Unknown garment: {gid}")
        layers.append(
            {
                "garment_id": gid,
                "category": garment.category,
                "cutout_path": settings.cutouts_dir / garment.cutout_filename,
            }
        )
    return layers


async def run_outfit_preview(
    spec: WorkflowSpec, model_id: str, view_id: str, layers: list[dict]
) -> PipelineResult:
    """Run the outfit workflow for one view; raises PipelineError on failure."""
    model = STOCK_MODELS_BY_ID[model_id]
    view = VIEWS_BY_ID[view_id]
    base = image_path(get_settings().stock_models_dir, model, view.id).read_bytes()
    inputs = {"stock_model": model, "view": view, "layers": layers}
    return await run_in_threadpool(run_workflow, spec, base, inputs)
