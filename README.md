# clozet

A virtual closet, inspired by Whering. Photograph your clothes, get clean
cut-outs, and (soon) preview outfits on a model.

![Closet grid](docs/closet.png)

## Status

**Step 1 (this):** photo upload, background removal, closet grid.
Next: model library with front/back/side views and an outfit builder, then a 3D
turn, then tagging and social.

## Run it

You need Docker with Compose.

```bash
cp .env.example .env   # optional, defaults work as is
docker compose up --build
```

- App: http://localhost:5173
- API docs: http://localhost:8000/docs

The first build downloads the rembg model (about 170 MB) into the backend image.
Source folders are mounted, so backend and frontend both hot reload.

## Layout

```
backend/            FastAPI + SQLModel (SQLite), images stored on a Docker volume
  app/bg_removal/   swappable background removers (rembg, comfyui, none)
  tests/            pytest suite
frontend/           React + TypeScript + Vite
comfyui/            ComfyUI workflows (API format), mounted into the backend
```

## API

| Method | Path | What it does |
| --- | --- | --- |
| `GET` | `/api/garments` | List garments, newest first |
| `POST` | `/api/garments` | Upload a photo (`multipart/form-data`, field `file`) and cut it out |
| `PATCH` | `/api/garments/{id}` | Rename a garment |
| `DELETE` | `/api/garments/{id}` | Remove a garment and its images |
| `GET` | `/media/cutouts/{id}.png` | Transparent cut-out |
| `GET` | `/media/originals/{id}.jpg` | Original photo |

## Background removal

Every remover takes photo bytes and returns a transparent PNG
(`app/bg_removal/base.py`). Choose one with `CLOZET_BG_REMOVER`:

- `rembg` (default): local, CPU only. Change the model with `CLOZET_REMBG_MODEL`.
- `comfyui`: runs a workflow on a ComfyUI server. See [comfyui/README.md](comfyui/README.md).
- `none`: keeps the photo as is. Used by the tests.

## Tests

```bash
docker compose exec backend python -m pytest
```
