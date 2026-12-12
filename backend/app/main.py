import io
import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlmodel import Session, select

from .bg_removal import BackgroundRemovalError, get_remover
from .config import get_settings
from .db import get_session, init_db
from .models import Garment, GarmentRead, GarmentUpdate

log = logging.getLogger("clozet")
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.originals_dir.mkdir(parents=True, exist_ok=True)
    settings.cutouts_dir.mkdir(parents=True, exist_ok=True)
    init_db()
    yield


app = FastAPI(title="Clozet API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)
settings.media_dir.mkdir(parents=True, exist_ok=True)
app.mount("/media", StaticFiles(directory=settings.media_dir), name="media")


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "bg_remover": settings.bg_remover}


@app.get("/api/garments", response_model=list[GarmentRead])
def list_garments(session: Session = Depends(get_session)) -> list[GarmentRead]:
    garments = session.exec(select(Garment).order_by(Garment.created_at.desc())).all()
    return [GarmentRead.from_garment(g) for g in garments]


@app.post("/api/garments", response_model=GarmentRead, status_code=201)
async def upload_garment(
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

    try:
        remover = get_remover()
        cutout_bytes = await run_in_threadpool(remover.remove, data)
        cutout = Image.open(io.BytesIO(cutout_bytes))
    except BackgroundRemovalError as exc:
        (settings.originals_dir / original_name).unlink(missing_ok=True)
        log.exception("Background removal failed")
        raise HTTPException(502, f"Background removal failed: {exc}")

    cutout_name = f"{garment_id}.png"
    cutout.save(settings.cutouts_dir / cutout_name, format="PNG")

    garment = Garment(
        id=garment_id,
        name=name.strip() or _default_name(file.filename),
        original_filename=original_name,
        cutout_filename=cutout_name,
        remover=remover.name,
        width=cutout.width,
        height=cutout.height,
    )
    session.add(garment)
    session.commit()
    session.refresh(garment)
    return GarmentRead.from_garment(garment)


@app.patch("/api/garments/{garment_id}", response_model=GarmentRead)
def rename_garment(
    garment_id: str, update: GarmentUpdate, session: Session = Depends(get_session)
) -> GarmentRead:
    garment = session.get(Garment, garment_id)
    if not garment:
        raise HTTPException(404, "Garment not found")
    garment.name = update.name.strip()
    session.add(garment)
    session.commit()
    session.refresh(garment)
    return GarmentRead.from_garment(garment)


@app.delete("/api/garments/{garment_id}", status_code=204)
def delete_garment(garment_id: str, session: Session = Depends(get_session)) -> None:
    garment = session.get(Garment, garment_id)
    if not garment:
        raise HTTPException(404, "Garment not found")
    (settings.originals_dir / garment.original_filename).unlink(missing_ok=True)
    (settings.cutouts_dir / garment.cutout_filename).unlink(missing_ok=True)
    session.delete(garment)
    session.commit()


def _default_name(filename: str | None) -> str:
    if not filename:
        return "Untitled"
    stem = filename.rsplit(".", 1)[0]
    return stem.replace("_", " ").replace("-", " ").strip()[:80] or "Untitled"
