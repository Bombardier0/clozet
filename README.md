# clozet

A virtual closet, inspired by Whering. Photograph your clothes, get clean
cut-outs, and build outfits on a model.

![Closet grid](docs/closet.png)

![Outfit builder](docs/outfits.png)

## Status

- **Step 1:** photo upload, background removal, closet grid.
- **Step 2:** stock model library, outfit builder with front, side and
  back views, saved outfits, and rendering through the outfit workflow.
- **Step 3 (this):** 360° turn of the dressed model, as a frame sequence from
  the turnaround workflow (drag, arrows, slider or spin).
- Next: tagging and social.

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
  app/stock_models.py  stock model library: views, garment anchors, placeholder images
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
| `PATCH` | `/api/garments/{id}` | Rename a garment or change its category |
| `DELETE` | `/api/garments/{id}` | Remove a garment and its images |
| `GET` | `/api/models` | Stock models, each with one image per view and garment anchor boxes |
| `GET` `POST` | `/api/outfits` | List or save outfits (model + garments, innermost layer first) |
| `GET` `PATCH` `DELETE` | `/api/outfits/{id}` | Read, change or delete an outfit |
| `POST` | `/api/renders` | Run the outfit workflow for a model, view and garments |
| `POST` | `/api/turnarounds` | Run the turnaround workflow: frames of the dressed model all the way round |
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
and the garment dialog shows it under "How it was made". `GET /api/workflows`
lists every workflow. `packshots.yaml` sketches four product views per garment
and runs fully mocked.

The outfit builder's **Render** button runs `outfit_preview.yaml` (choose
another with `CLOZET_OUTFIT_WORKFLOW`):

```
Pose the model  generate_pose     z-image-turbo         mock (keeps the stock model image)
                check_pose        claude-haiku-4-5      mock
Dress           apply_garments    gemini-nano-banana-2  mock (layers the cut-outs in 2D)
Finish          upscale_final     seedvr2-x4            mock
                product_closeup   gemini-nano-banana-2  mock
```

The workflow gets the stock model image for the view as its input image, plus
the model, the view and the garment layers as inputs
(`app/pipeline/outfit.py`). A real engine for `pose_generation` or `dressing`
takes the same inputs.

The **360° turn** button runs `turnaround.yaml` (choose another with
`CLOZET_TURNAROUND_WORKFLOW`):

```
Pose the model  generate_pose     z-image-turbo         mock
Dress           apply_garments    gemini-nano-banana-2  mock
Turn around     orbit             wan-2.2-i2v-orbit     mock (36 frames, every 10°)
                check_frames      claude-haiku-4-5      mock
Finish          upscale_frames    seedvr2-x4            mock
```

A turnaround step puts its frames in `ctx.frames` as `(angle, image)` pairs.
The mock redraws the placeholder model at each angle and layers the cut-outs
in 2D. A real engine (an orbit video model or a multi-view model in ComfyUI)
takes the dressed front image and returns frames the same way; the number of
frames comes from the step's `frames` param and the viewer adapts to it.

The viewer is a frame sequence rather than a Three.js model on purpose: a
generative pipeline gives images, not meshes, and frames work on any device.
A real 3D model is only worth it if garments ever come as 3D assets.

![360° turn](docs/turn.png)

## Models and views

Stock models live in `backend/app/stock_models.py`. Their images are flat
placeholder mannequins drawn with Pillow on first start; swap in photos or
generated renders by replacing the images and adjusting the anchor boxes.

A view is a **turn angle** (front 0°, sides 90° and 270°, back 180°), not a
fixed name. For each view the API returns where each garment category sits
(anchor boxes) and how a front-facing cut-out is squeezed and mirrored at that
angle, so in-between angles for the 3D turn can be added without changing the
API. The live preview in the app and the mock dressing step use the same
placement maths, so the preview and the render line up.

For now the back and side views reuse the front photo of each garment
(mirrored or squeezed). Real back views will come from the packshots workflow.

Garments get a category (top, bottom, dress, outerwear, shoes, accessory) that
decides where they sit and their default layer. It is guessed from the file
name on upload and can be changed in the garment dialog.

## Tests

```bash
docker compose exec backend python -m pytest
```
