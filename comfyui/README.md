# ComfyUI workflows

Put ComfyUI workflows exported with **Save (API format)** here. The folder is
mounted read-only into the backend container at `/comfyui`.

To use one for background removal, set these in a `.env` file next to
`docker-compose.yml` (see `.env.example`):

```
CLOZET_BG_REMOVER=comfyui
CLOZET_COMFYUI_URL=http://host.docker.internal:8188
CLOZET_COMFYUI_WORKFLOW=/comfyui/remove_background.json
CLOZET_COMFYUI_INPUT_NODE=<id of the LoadImage node>
CLOZET_COMFYUI_OUTPUT_NODE=<id of the SaveImage node>
```
