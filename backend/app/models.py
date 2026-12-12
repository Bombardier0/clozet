from datetime import datetime, timezone
import uuid

from typing import Annotated, Any

from pydantic import AfterValidator
from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel

from .tagging import clean_tags
from .stock_models import CATEGORIES, STOCK_MODELS_BY_ID, VIEWS_BY_ID


def _now() -> datetime:
    return datetime.now(timezone.utc)


# --- Accounts --------------------------------------------------------------------


class User(SQLModel, table=True):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex, primary_key=True)
    username: str = Field(index=True, unique=True)
    password_hash: str
    created_at: datetime = Field(default_factory=_now)


class AuthToken(SQLModel, table=True):
    token: str = Field(primary_key=True)
    user_id: str = Field(foreign_key="user.id", index=True)
    created_at: datetime = Field(default_factory=_now)


# --- Garments ---------------------------------------------------------------------


class Garment(SQLModel, table=True):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex, primary_key=True)
    # Empty for garments from before accounts; the first account claims them.
    owner_id: str | None = Field(default=None, index=True)
    name: str = ""
    # Where the garment goes on a model: top, bottom, dress, outerwear, shoes, accessory.
    category: str = "top"
    original_filename: str
    cutout_filename: str
    workflow: str
    width: int
    height: int
    # What the workflow learned about the garment (colour, category, ...).
    attributes: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    # Tags by group, e.g. {"colour": ["red"], "season": ["spring", "summer"]}.
    # The Describe step fills them in; the owner can edit them.
    tags: dict[str, list[str]] = Field(default_factory=dict, sa_column=Column(JSON))
    # One entry per step run: block, step, kind, model, engine, status, timing.
    pipeline: list[dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=_now, index=True)


class GarmentRead(SQLModel):
    id: str
    name: str
    category: str
    workflow: str
    width: int
    height: int
    attributes: dict[str, Any]
    tags: dict[str, list[str]]
    pipeline: list[dict[str, Any]]
    created_at: datetime
    original_url: str
    cutout_url: str

    @classmethod
    def from_garment(cls, g: Garment) -> "GarmentRead":
        return cls(
            id=g.id,
            name=g.name,
            category=g.category,
            workflow=g.workflow,
            width=g.width,
            height=g.height,
            attributes=g.attributes or {},
            tags=g.tags or {},
            pipeline=g.pipeline or [],
            created_at=g.created_at,
            original_url=f"/media/originals/{g.original_filename}",
            cutout_url=f"/media/cutouts/{g.cutout_filename}",
        )


def _check_category(v: str) -> str:
    if v not in CATEGORIES:
        raise ValueError(f"category must be one of {', '.join(CATEGORIES)}")
    return v


def _check_model(v: str) -> str:
    if v not in STOCK_MODELS_BY_ID:
        raise ValueError(f"unknown model {v!r}")
    return v


def _check_view(v: str) -> str:
    if v not in VIEWS_BY_ID:
        raise ValueError(f"view must be one of {', '.join(VIEWS_BY_ID)}")
    return v


def _check_garment_ids(v: list[str]) -> list[str]:
    if len(v) != len(set(v)):
        raise ValueError("a garment can only be worn once")
    if len(v) > 20:
        raise ValueError("an outfit can have at most 20 garments")
    return v


Category = Annotated[str, AfterValidator(_check_category)]
ModelId = Annotated[str, AfterValidator(_check_model)]
ViewId = Annotated[str, AfterValidator(_check_view)]
# Garment ids from the innermost layer to the outermost.
GarmentIds = Annotated[list[str], AfterValidator(_check_garment_ids)]


Tags = Annotated[dict[str, list[str]], AfterValidator(clean_tags)]


class GarmentUpdate(SQLModel):
    name: str | None = None
    category: Category | None = None
    # Replaces every tag group given; groups left out stay as they are.
    tags: Tags | None = None


# --- Outfits -------------------------------------------------------------------


class Outfit(SQLModel, table=True):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex, primary_key=True)
    owner_id: str | None = Field(default=None, index=True)
    name: str = ""
    model_id: str
    garment_ids: list[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    created_at: datetime = Field(default_factory=_now, index=True)
    updated_at: datetime = Field(default_factory=_now)


class OutfitCreate(SQLModel):
    name: str = ""
    model_id: ModelId
    garment_ids: GarmentIds = []


class OutfitUpdate(SQLModel):
    name: str | None = None
    model_id: ModelId | None = None
    garment_ids: GarmentIds | None = None


class OutfitRead(SQLModel):
    id: str
    name: str
    model_id: str
    garment_ids: list[str]
    created_at: datetime
    updated_at: datetime


# --- Renders -------------------------------------------------------------------


class RenderRequest(SQLModel):
    model_id: ModelId
    view: ViewId = "front"
    garment_ids: GarmentIds = []


class TurnaroundRequest(SQLModel):
    model_id: ModelId
    garment_ids: GarmentIds = []


class TurnFrame(SQLModel):
    angle: int
    image_url: str


class TurnaroundRead(SQLModel):
    workflow: str
    model_id: str
    garment_ids: list[str]
    # Evenly spaced angles for a full turn, starting at the front (0 degrees).
    frames: list[TurnFrame]
    pipeline: list[dict[str, Any]]


class RenderRead(SQLModel):
    image_url: str
    workflow: str
    model_id: str
    view: str
    garment_ids: list[str]
    pipeline: list[dict[str, Any]]


# --- Social --------------------------------------------------------------------


class Follow(SQLModel, table=True):
    follower_id: str = Field(foreign_key="user.id", primary_key=True)
    followee_id: str = Field(foreign_key="user.id", primary_key=True, index=True)
    created_at: datetime = Field(default_factory=_now)


class Post(SQLModel, table=True):
    """An outfit shared to the feed.

    The post keeps its own render and a copy of the garments, so it stays the
    same when the outfit or the closet changes later.
    """

    id: str = Field(default_factory=lambda: uuid.uuid4().hex, primary_key=True)
    user_id: str = Field(foreign_key="user.id", index=True)
    outfit_id: str | None = None
    caption: str = ""
    model_id: str
    image_filename: str
    garments: list[dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=_now, index=True)


class Like(SQLModel, table=True):
    user_id: str = Field(foreign_key="user.id", primary_key=True)
    post_id: str = Field(foreign_key="post.id", primary_key=True, index=True)
    created_at: datetime = Field(default_factory=_now)
