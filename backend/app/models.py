from datetime import datetime, timezone
import uuid

from sqlmodel import Field, SQLModel


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Garment(SQLModel, table=True):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex, primary_key=True)
    name: str = ""
    original_filename: str
    cutout_filename: str
    remover: str
    width: int
    height: int
    created_at: datetime = Field(default_factory=_now, index=True)


class GarmentRead(SQLModel):
    id: str
    name: str
    remover: str
    width: int
    height: int
    created_at: datetime
    original_url: str
    cutout_url: str

    @classmethod
    def from_garment(cls, g: Garment) -> "GarmentRead":
        return cls(
            id=g.id,
            name=g.name,
            remover=g.remover,
            width=g.width,
            height=g.height,
            created_at=g.created_at,
            original_url=f"/media/originals/{g.original_filename}",
            cutout_url=f"/media/cutouts/{g.cutout_filename}",
        )


class GarmentUpdate(SQLModel):
    name: str
