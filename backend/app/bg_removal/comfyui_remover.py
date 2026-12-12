"""Background removal through a ComfyUI workflow.

Export the workflow from ComfyUI with "Save (API format)" and point
``CLOZET_COMFYUI_WORKFLOW`` at the JSON file. Then set:

- ``CLOZET_COMFYUI_INPUT_NODE``: id of the ``LoadImage`` node that receives the photo
- ``CLOZET_COMFYUI_OUTPUT_NODE``: id of the ``SaveImage`` / ``PreviewImage`` node
  whose output is the cut-out

The remover uploads the photo, queues the workflow, waits for it to finish and
downloads the first image the output node produced.
"""

import copy
import json
import time
import uuid
from pathlib import Path

import httpx

from .base import BackgroundRemovalError


class ComfyUIRemover:
    name = "comfyui"

    def __init__(
        self,
        base_url: str,
        workflow_path: str,
        input_node: str,
        output_node: str,
        timeout: float = 120.0,
        client: httpx.Client | None = None,
    ) -> None:
        if not workflow_path:
            raise BackgroundRemovalError("CLOZET_COMFYUI_WORKFLOW is not set")
        self.workflow = json.loads(Path(workflow_path).read_text())
        if input_node not in self.workflow:
            raise BackgroundRemovalError(f"input node {input_node!r} not in workflow")
        if output_node not in self.workflow:
            raise BackgroundRemovalError(f"output node {output_node!r} not in workflow")
        self.input_node = input_node
        self.output_node = output_node
        self.timeout = timeout
        self.client = client or httpx.Client(base_url=base_url.rstrip("/"), timeout=30.0)
        self.client_id = uuid.uuid4().hex

    def remove(self, image_bytes: bytes) -> bytes:
        filename = f"clozet_{uuid.uuid4().hex}.png"
        upload = self.client.post(
            "/upload/image",
            files={"image": (filename, image_bytes, "application/octet-stream")},
            data={"overwrite": "true"},
        )
        upload.raise_for_status()
        uploaded_name = upload.json()["name"]

        prompt = copy.deepcopy(self.workflow)
        prompt[self.input_node]["inputs"]["image"] = uploaded_name
        queued = self.client.post("/prompt", json={"prompt": prompt, "client_id": self.client_id})
        queued.raise_for_status()
        prompt_id = queued.json()["prompt_id"]

        image_info = self._wait_for_output(prompt_id)
        view = self.client.get(
            "/view",
            params={
                "filename": image_info["filename"],
                "subfolder": image_info.get("subfolder", ""),
                "type": image_info.get("type", "output"),
            },
        )
        view.raise_for_status()
        return view.content

    def _wait_for_output(self, prompt_id: str) -> dict:
        deadline = time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            history = self.client.get(f"/history/{prompt_id}")
            history.raise_for_status()
            entry = history.json().get(prompt_id)
            if entry:
                status = entry.get("status", {})
                if status.get("status_str") == "error":
                    raise BackgroundRemovalError("ComfyUI workflow failed")
                images = entry.get("outputs", {}).get(self.output_node, {}).get("images", [])
                if images:
                    return images[0]
                if status.get("completed"):
                    raise BackgroundRemovalError("ComfyUI output node produced no image")
            time.sleep(0.5)
        raise BackgroundRemovalError("Timed out waiting for ComfyUI")
