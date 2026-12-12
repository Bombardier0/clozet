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
  app/pipeline/     workflow runner: blocks of steps, one runner per step kind
  app/bg_removal/   background removal engines (rembg, comfyui, none)
  workflows/        workflow definitions (YAML)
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
| `GET` | `/api/workflows` | Workflows as blocks of steps, with each step's model |
| `GET` | `/media/cutouts/{id}.png` | Transparent cut-out |
| `GET` | `/media/originals/{id}.jpg` | Original photo |

## Workflows

Image processing is described as **workflows made of blocks of steps**, in
`backend/workflows/*.yaml`. Each step names its `kind`, the `model` it uses and
the `engine` that runs it:

| Engine | Meaning |
| --- | --- |
| `rembg`, `pillow` | a local library, runs now |
| `comfyui` | a workflow on a ComfyUI server ([comfyui/README.md](comfyui/README.md)) |
| `mock` | simulated until the real model is wired up |

Every upload goes through `ingest.yaml`:

```
Cut out    remove_background   u2net              rembg
           crop                alpha-bbox         pillow
Describe   describe_garment    claude-haiku-4-5   mock (dominant colour only)
Enlarge    upscale             seedvr2-x2         mock
```

Each garment records which steps ran, with which model and how long they took,
and the garment dialog shows it under "How it was made". `packshots.yaml` and
`outfit_preview.yaml` sketch the next stages (four product views, then dressing
a posed model) and run fully mocked for now. `GET /api/workflows` lists them all.

## Tests

```bash
docker compose exec backend python -m pytest
```
