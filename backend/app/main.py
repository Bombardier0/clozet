import io
import shutil
import uuid
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlmodel import Session, select

from .auth import CurrentUser
from .auth import router as auth_router
from .config import get_settings
from .db import get_session, init_db
from .models import (
    Garment,
    GarmentRead,
    GarmentUpdate,
    Outfit,
    OutfitCreate,
    OutfitRead,
    OutfitUpdate,
    RenderRead,
    RenderRequest,
    TurnaroundRead,
    TurnaroundRequest,
    TurnFrame,
    _now,
)
from .rendering import garment_layers, run_outfit_preview
from .social import router as social_router
from .tagging import TAG_GROUPS, category_from_name, clean_tags, merge_tags
from .pipeline import PipelineError, WorkflowSpec, load_workflows, run_workflow
from .stock_models import (
    CATEGORIES,
    CATEGORY_LAYER,
    STOCK_MODELS,
    STOCK_MODELS_BY_ID,
    VIEWS_BY_ID,
    ensure_placeholders,
    image_path,
    turn_image_path,
)

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.originals_dir.mkdir(parents=True, exist_ok=True)
    settings.cutouts_dir.mkdir(parents=True, exist_ok=True)
    settings.renders_dir.mkdir(parents=True, exist_ok=True)
    settings.posts_dir.mkdir(parents=True, exist_ok=True)
    ensure_placeholders(settings.stock_models_dir)
    init_db()
    app.state.workflows = load_workflows(settings.workflows_dir)
    if settings.ingest_workflow not in app.state.workflows:
        raise RuntimeError(
            f"Ingest workflow {settings.ingest_workflow!r} not found in {settings.workflows_dir}"
        )
    yield


app = FastAPI(title="Clozet API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(auth_router)
app.include_router(social_router)
settings.media_dir.mkdir(parents=True, exist_ok=True)
app.mount("/media", StaticFiles(directory=settings.media_dir), name="media")


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "ingest_workflow": settings.ingest_workflow}


@app.get("/api/workflows")
def list_workflows() -> list[dict]:
    """Every workflow, as blocks of steps with the model each step uses."""
    return [spec.describe() for spec in app.state.workflows.values()]


@app.get("/api/tags")
def tag_groups() -> dict:
    """The tag groups, in the order the app shows them."""
    return {"groups": TAG_GROUPS}


def _own_garment(session: Session, garment_id: str, user) -> Garment:
    garment = session.get(Garment, garment_id)
    if not garment or garment.owner_id != user.id:
        raise HTTPException(404, "Garment not found")
    return garment


@app.get("/api/garments", response_model=list[GarmentRead])
def list_garments(user: CurrentUser, session: Session = Depends(get_session)) -> list[GarmentRead]:
    garments = session.exec(
        select(Garment).where(Garment.owner_id == user.id).order_by(Garment.created_at.desc())
    ).all()
    return [GarmentRead.from_garment(g) for g in garments]


@app.post("/api/garments", response_model=GarmentRead, status_code=201)
async def upload_garment(
    user: CurrentUser,
    file: UploadFile = File(...),
    name: str = Form(""),
    session: Session = Depends(get_session),
) -> GarmentRead:
    data = await file.read()
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, f"Image is larger than {settings.max_upload_mb} MB")

    try:
        image = Image.open(io.BytesIO(data))
        image.verify()
        image = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    except (UnidentifiedImageError, OSError):
        raise HTTPException(400, "File is not a readable image")

    garment_id = uuid.uuid4().hex
    original_name = f"{garment_id}.jpg"
    image.save(settings.originals_dir / original_name, format="JPEG", quality=90)

    spec: WorkflowSpec = app.state.workflows[settings.ingest_workflow]
    try:
        result = await run_in_threadpool(run_workflow, spec, data, {"filename": file.filename})
        cutout = Image.open(io.BytesIO(result.image))
    except PipelineError as exc:
        (settings.originals_dir / original_name).unlink(missing_ok=True)
        raise HTTPException(502, f"Processing failed at {exc}")

    cutout_name = f"{garment_id}.png"
    cutout.save(settings.cutouts_dir / cutout_name, format="PNG")

    try:
        tags = clean_tags(result.attributes.get("tags") or {})
    except ValueError:
        tags = {}
    garment = Garment(
        id=garment_id,
        owner_id=user.id,
        name=name.strip() or _default_name(file.filename),
        category=_guess_category(file.filename, result.attributes.get("category")),
        original_filename=original_name,
        cutout_filename=cutout_name,
        workflow=spec.id,
        width=cutout.width,
        height=cutout.height,
        attributes=result.attributes,
        tags=merge_tags({}, tags),
        pipeline=[r.to_dict() for r in result.runs],
    )
    session.add(garment)
    session.commit()
    session.refresh(garment)
    return GarmentRead.from_garment(garment)


@app.patch("/api/garments/{garment_id}", response_model=GarmentRead)
def update_garment(
    garment_id: str, update: GarmentUpdate, user: CurrentUser, session: Session = Depends(get_session)
) -> GarmentRead:
    garment = _own_garment(session, garment_id, user)
    if update.name is not None:
        garment.name = update.name.strip()
    if update.category is not None:
        garment.category = update.category
    if update.tags is not None:
        garment.tags = merge_tags(garment.tags, update.tags)
    session.add(garment)
    session.commit()
    session.refresh(garment)
    return GarmentRead.from_garment(garment)


@app.delete("/api/garments/{garment_id}", status_code=204)
def delete_garment(
    garment_id: str, user: CurrentUser, session: Session = Depends(get_session)
) -> None:
    garment = _own_garment(session, garment_id, user)
    (settings.originals_dir / garment.original_filename).unlink(missing_ok=True)
    (settings.cutouts_dir / garment.cutout_filename).unlink(missing_ok=True)
    for outfit in session.exec(select(Outfit).where(Outfit.owner_id == user.id)).all():
        if garment_id in outfit.garment_ids:
            outfit.garment_ids = [g for g in outfit.garment_ids if g != garment_id]
            session.add(outfit)
    session.delete(garment)
    session.commit()


# --- Stock models ----------------------------------------------------------------


@app.get("/api/models")
def list_models() -> dict:
    """Stock models with one image per view, plus where each garment category sits."""
    return {
        "categories": [{"id": c, "layer": CATEGORY_LAYER[c]} for c in CATEGORIES],
        "models": [m.to_dict("/media/models") for m in STOCK_MODELS],
    }


# --- Outfits ----------------------------------------------------------------------


def _check_garments_exist(session: Session, ids: list[str], user) -> None:
    missing = [
        i for i in ids if (g := session.get(Garment, i)) is None or g.owner_id != user.id
    ]
    if missing:
        raise HTTPException(400, f"Unknown garment(s): {', '.join(missing)}")


def _outfit_read(o: Outfit) -> OutfitRead:
    return OutfitRead.model_validate(o, from_attributes=True)


@app.get("/api/outfits", response_model=list[OutfitRead])
def list_outfits(user: CurrentUser, session: Session = Depends(get_session)) -> list[OutfitRead]:
    outfits = session.exec(
        select(Outfit).where(Outfit.owner_id == user.id).order_by(Outfit.updated_at.desc())
    ).all()
    return [_outfit_read(o) for o in outfits]


@app.post("/api/outfits", response_model=OutfitRead, status_code=201)
def create_outfit(
    body: OutfitCreate, user: CurrentUser, session: Session = Depends(get_session)
) -> OutfitRead:
    _check_garments_exist(session, body.garment_ids, user)
    outfit = Outfit(
        owner_id=user.id,
        name=body.name.strip()[:80] or "Untitled outfit",
        model_id=body.model_id,
        garment_ids=body.garment_ids,
    )
    session.add(outfit)
    session.commit()
    session.refresh(outfit)
    return _outfit_read(outfit)


@app.get("/api/outfits/{outfit_id}", response_model=OutfitRead)
def get_outfit(
    outfit_id: str, user: CurrentUser, session: Session = Depends(get_session)
) -> OutfitRead:
    return _outfit_read(own_outfit(session, outfit_id, user))


def own_outfit(session: Session, outfit_id: str, user) -> Outfit:
    outfit = session.get(Outfit, outfit_id)
    if not outfit or outfit.owner_id != user.id:
        raise HTTPException(404, "Outfit not found")
    return outfit


@app.patch("/api/outfits/{outfit_id}", response_model=OutfitRead)
def update_outfit(
    outfit_id: str, body: OutfitUpdate, user: CurrentUser, session: Session = Depends(get_session)
) -> OutfitRead:
    outfit = own_outfit(session, outfit_id, user)
    if body.name is not None:
        outfit.name = body.name.strip()[:80] or "Untitled outfit"
    if body.model_id is not None:
        outfit.model_id = body.model_id
    if body.garment_ids is not None:
        _check_garments_exist(session, body.garment_ids, user)
        outfit.garment_ids = body.garment_ids
    outfit.updated_at = _now()
    session.add(outfit)
    session.commit()
    session.refresh(outfit)
    return _outfit_read(outfit)


@app.delete("/api/outfits/{outfit_id}", status_code=204)
def delete_outfit(
    outfit_id: str, user: CurrentUser, session: Session = Depends(get_session)
) -> None:
    outfit = own_outfit(session, outfit_id, user)
    session.delete(outfit)
    session.commit()


# --- Renders ----------------------------------------------------------------------

MAX_RENDERS_KEPT = 100


@app.post("/api/renders", response_model=RenderRead, status_code=201)
async def render_outfit(
    body: RenderRequest, user: CurrentUser, session: Session = Depends(get_session)
) -> RenderRead:
    """Run the outfit workflow: dress a stock model in garments, from one view.

    ``garment_ids`` go from the innermost layer to the outermost.
    """
    spec = app.state.workflows.get(settings.outfit_workflow)
    if spec is None:
        raise HTTPException(503, f"Outfit workflow {settings.outfit_workflow!r} is not installed")
    model = STOCK_MODELS_BY_ID[body.model_id]
    view = VIEWS_BY_ID[body.view]
    layers = garment_layers(session, body.garment_ids, user)
    try:
        result = await run_outfit_preview(spec, model.id, view.id, layers)
    except PipelineError as exc:
        raise HTTPException(502, f"Rendering failed at {exc}")

    name = f"{uuid.uuid4().hex}.png"
    (settings.renders_dir / name).write_bytes(result.image)
    _prune_renders()
    return RenderRead(
        image_url=f"/media/renders/{name}",
        workflow=spec.id,
        model_id=model.id,
        view=view.id,
        garment_ids=body.garment_ids,
        pipeline=[r.to_dict() for r in result.runs],
    )


MAX_TURNAROUNDS_KEPT = 20


@app.post("/api/turnarounds", response_model=TurnaroundRead, status_code=201)
async def turn_outfit(
    body: TurnaroundRequest, user: CurrentUser, session: Session = Depends(get_session)
) -> TurnaroundRead:
    """Run the turnaround workflow: frames of the dressed model all the way round.

    ``garment_ids`` go from the innermost layer to the outermost.
    """
    spec = app.state.workflows.get(settings.turnaround_workflow)
    if spec is None:
        raise HTTPException(
            503, f"Turnaround workflow {settings.turnaround_workflow!r} is not installed"
        )
    model = STOCK_MODELS_BY_ID[body.model_id]
    layers = garment_layers(session, body.garment_ids, user)
    front = VIEWS_BY_ID["front"]
    base = image_path(settings.stock_models_dir, model, front.id).read_bytes()
    inputs = {
        "stock_model": model,
        "view": front,
        "layers": layers,
        "turn_image": lambda angle: turn_image_path(
            settings.stock_models_dir, model, angle
        ).read_bytes(),
    }
    try:
        result = await run_in_threadpool(run_workflow, spec, base, inputs)
    except PipelineError as exc:
        raise HTTPException(502, f"Turnaround failed at {exc}")
    if not result.frames:
        raise HTTPException(502, f"Workflow {spec.id!r} returned no frames")

    folder_name = f"turn-{uuid.uuid4().hex}"
    folder = settings.renders_dir / folder_name
    folder.mkdir(parents=True)
    frames = []
    for i, (angle, data) in enumerate(result.frames):
        name = f"{i:03d}-{angle:03d}.png"
        (folder / name).write_bytes(data)
        frames.append(TurnFrame(angle=angle, image_url=f"/media/renders/{folder_name}/{name}"))
    _prune_turnarounds()
    return TurnaroundRead(
        workflow=spec.id,
        model_id=model.id,
        garment_ids=body.garment_ids,
        frames=frames,
        pipeline=[r.to_dict() for r in result.runs],
    )


def _prune_turnarounds() -> None:
    folders = sorted(settings.renders_dir.glob("turn-*"), key=lambda p: p.stat().st_mtime)
    for old in folders[:-MAX_TURNAROUNDS_KEPT]:
        shutil.rmtree(old, ignore_errors=True)


def _prune_renders() -> None:
    renders = sorted(settings.renders_dir.glob("*.png"), key=lambda p: p.stat().st_mtime)
    for old in renders[:-MAX_RENDERS_KEPT]:
        old.unlink(missing_ok=True)


def _guess_category(filename: str | None, detected: str | None = None) -> str:
    """Category from the analysis step when it knows, else from the file name."""
    if detected in CATEGORIES:
        return detected
    return category_from_name(filename) or "top"


def _default_name(filename: str | None) -> str:
    if not filename:
        return "Untitled"
    stem = filename.rsplit(".", 1)[0]
    return stem.replace("_", " ").replace("-", " ").strip()[:80] or "Untitled"
