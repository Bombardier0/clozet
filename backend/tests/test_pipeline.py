import dataclasses
import io
from pathlib import Path

import pytest
from PIL import Image

from app.pipeline import PipelineError, load_workflows, run_workflow
from app.pipeline.spec import WorkflowSpecError, parse_workflow

SHIPPED = Path(__file__).resolve().parent.parent / "workflows"


def png(colour=(30, 45, 90, 255), size=(40, 60)) -> bytes:
    image = Image.new("RGBA", (100, 100), (0, 0, 0, 0))
    image.paste(Image.new("RGBA", size, colour), (30, 20))
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return buf.getvalue()


def as_mock(spec):
    """Same workflow with every step on the mock engine (no model downloads)."""
    blocks = tuple(
        dataclasses.replace(b, steps=tuple(dataclasses.replace(s, engine="mock") for s in b.steps))
        for b in spec.blocks
    )
    return dataclasses.replace(spec, blocks=blocks)


def test_shipped_workflows_load():
    specs = load_workflows(SHIPPED)
    assert {"ingest", "packshots", "outfit_preview"} <= set(specs)
    for spec in specs.values():
        for block in spec.blocks:
            for step in block.steps:
                assert step.model, f"{spec.id}.{step.id} has no model"


@pytest.mark.parametrize("workflow_id", ["ingest", "packshots", "outfit_preview"])
def test_shipped_workflows_run_in_mock_mode(workflow_id):
    spec = as_mock(load_workflows(SHIPPED)[workflow_id])
    result = run_workflow(spec, png())
    expected = [s.id for b in spec.blocks for s in b.steps]
    assert [r.step for r in result.runs] == expected
    assert all(r.status in ("ok", "mocked") for r in result.runs)


def test_crop_and_analysis():
    spec = parse_workflow(
        {
            "id": "t",
            "blocks": [
                {
                    "id": "b",
                    "steps": [
                        {"id": "crop", "kind": "crop_to_content", "engine": "pillow", "model": "x", "params": {"padding": 0}},
                        {"id": "describe", "kind": "garment_analysis", "model": "llm"},
                    ],
                }
            ],
        }
    )
    result = run_workflow(spec, png())
    assert Image.open(io.BytesIO(result.image)).size == (40, 60)
    assert result.attributes["colour"] == "navy"


def test_failure_names_the_step():
    spec = parse_workflow(
        {
            "id": "t",
            "blocks": [
                {
                    "id": "b",
                    "name": "Describe",
                    "steps": [{"id": "describe", "kind": "garment_analysis", "engine": "comfyui", "model": "llm"}],
                }
            ],
        }
    )
    with pytest.raises(PipelineError) as err:
        run_workflow(spec, png())
    assert "Describe / describe" in str(err.value)
    assert err.value.runs[-1].status == "failed"


def test_spec_validation():
    with pytest.raises(WorkflowSpecError):
        parse_workflow({"id": "t", "blocks": [{"id": "b", "steps": [{"id": "s", "kind": "upscale"}]}]})
    with pytest.raises(WorkflowSpecError):
        parse_workflow(
            {
                "id": "t",
                "blocks": [
                    {"id": "a", "steps": [{"id": "s", "kind": "k", "model": "m"}]},
                    {"id": "b", "steps": [{"id": "s", "kind": "k", "model": "m"}]},
                ],
            }
        )
