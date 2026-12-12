import json

import httpx
import pytest

from app.bg_removal.base import BackgroundRemovalError
from app.bg_removal.comfyui_remover import ComfyUIRemover

WORKFLOW = {
    "1": {"class_type": "LoadImage", "inputs": {"image": "placeholder.png"}},
    "2": {"class_type": "RemoveBackground", "inputs": {"image": ["1", 0]}},
    "3": {"class_type": "SaveImage", "inputs": {"images": ["2", 0]}},
}


@pytest.fixture
def workflow_file(tmp_path):
    path = tmp_path / "workflow.json"
    path.write_text(json.dumps(WORKFLOW))
    return str(path)


def make_client(seen):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/upload/image":
            return httpx.Response(200, json={"name": "uploaded.png"})
        if request.url.path == "/prompt":
            seen["prompt"] = json.loads(request.content)["prompt"]
            return httpx.Response(200, json={"prompt_id": "p1"})
        if request.url.path == "/history/p1":
            return httpx.Response(
                200,
                json={
                    "p1": {
                        "status": {"status_str": "success", "completed": True},
                        "outputs": {"3": {"images": [{"filename": "out.png", "type": "output"}]}},
                    }
                },
            )
        if request.url.path == "/view":
            seen["view"] = dict(request.url.params)
            return httpx.Response(200, content=b"PNGDATA")
        return httpx.Response(404)

    return httpx.Client(base_url="http://comfy", transport=httpx.MockTransport(handler))


def test_runs_workflow_and_returns_output(workflow_file):
    seen = {}
    remover = ComfyUIRemover("http://comfy", workflow_file, "1", "3", client=make_client(seen))
    assert remover.remove(b"photo") == b"PNGDATA"
    assert seen["prompt"]["1"]["inputs"]["image"] == "uploaded.png"
    assert seen["view"]["filename"] == "out.png"
    # The stored workflow template is not mutated.
    assert remover.workflow["1"]["inputs"]["image"] == "placeholder.png"


def test_rejects_unknown_nodes(workflow_file):
    with pytest.raises(BackgroundRemovalError):
        ComfyUIRemover("http://comfy", workflow_file, "99", "3")
