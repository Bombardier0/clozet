# ComfyUI workflows

Put ComfyUI workflows exported with **Save (API format)** here. The folder is
mounted read-only into the backend container at `/comfyui`.

To run a workflow step on ComfyUI, set its engine to `comfyui` in
`backend/workflows/*.yaml` and point it at the file and nodes:

```yaml
- id: remove_background
  kind: background_removal
  engine: comfyui
  model: birefnet            # informational: the model the ComfyUI graph uses
  params:
    workflow: /comfyui/remove_background.json
    input_node: "12"         # id of the LoadImage node that receives the photo
    output_node: "27"        # id of the SaveImage node whose image is the result
```

Set `CLOZET_COMFYUI_URL` in `.env` if ComfyUI is not on the host at port 8188.
Only `background_removal` can run on ComfyUI so far.
