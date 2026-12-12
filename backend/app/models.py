from datetime import datetime, timezone
import uuid

from typing import Any

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Garment(SQLModel, table=True):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex, primary_key=True)
    name: str = ""
    original_filename: str
    cutout_filename: str
    workflow: str
    width: int
    height: int
    # What the workflow learned about the garment (colour, category, ...).
    attributes: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    # One entry per step run: block, step, kind, model, engine, status, timing.
    pipeline: list[dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=_now, index=True)


class GarmentRead(SQLModel):
    id: str
    name: str
    workflow: str
    width: int
    height: int
    attributes: dict[str, Any]
    pipeline: list[dict[str, Any]]
    created_at: datetime
    original_url: str
    cutout_url: str

    @classmethod
    def from_garment(cls, g: Garment) -> "GarmentRead":
        return cls(
            id=g.id,
            name=g.name,
            workflow=g.workflow,
            width=g.width,
            height=g.height,
            attributes=g.attributes or {},
            pipeline=g.pipeline or [],
            created_at=g.created_at,
            original_url=f"/media/originals/{g.original_filename}",
            cutout_url=f"/media/cutouts/{g.cutout_filename}",
        )


class GarmentUpdate(SQLModel):
    name: str
