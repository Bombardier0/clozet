from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


class WorkflowSpecError(ValueError):
    """Raised when a workflow file is malformed."""


@dataclass(frozen=True)
class StepSpec:
    id: str
    kind: str
    model: str
    engine: str = "mock"
    params: dict[str, Any] = field(default_factory=dict)

    def describe(self) -> dict[str, Any]:
        return {"id": self.id, "kind": self.kind, "model": self.model, "engine": self.engine}


@dataclass(frozen=True)
class BlockSpec:
    id: str
    name: str
    steps: tuple[StepSpec, ...]


@dataclass(frozen=True)
class WorkflowSpec:
    id: str
    name: str
    description: str
    blocks: tuple[BlockSpec, ...]

    def describe(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "blocks": [
                {"id": b.id, "name": b.name, "steps": [s.describe() for s in b.steps]}
                for b in self.blocks
            ],
        }


def _require(data: dict, key: str, where: str) -> Any:
    if key not in data or data[key] in (None, ""):
        raise WorkflowSpecError(f"{where}: missing {key!r}")
    return data[key]


def parse_workflow(data: dict[str, Any], source: str = "workflow") -> WorkflowSpec:
    wf_id = _require(data, "id", source)
    blocks = []
    seen_steps: set[str] = set()
    for b in _require(data, "blocks", wf_id):
        block_id = _require(b, "id", f"{wf_id} block")
        steps = []
        for s in _require(b, "steps", f"{wf_id}.{block_id}"):
            where = f"{wf_id}.{block_id} step"
            step_id = _require(s, "id", where)
            if step_id in seen_steps:
                raise WorkflowSpecError(f"{wf_id}: duplicate step id {step_id!r}")
            seen_steps.add(step_id)
            steps.append(
                StepSpec(
                    id=step_id,
                    kind=_require(s, "kind", f"{where} {step_id}"),
                    model=_require(s, "model", f"{where} {step_id}"),
                    engine=s.get("engine", "mock"),
                    params=dict(s.get("params") or {}),
                )
            )
        blocks.append(BlockSpec(id=block_id, name=b.get("name", block_id), steps=tuple(steps)))
    return WorkflowSpec(
        id=wf_id,
        name=data.get("name", wf_id),
        description=data.get("description", ""),
        blocks=tuple(blocks),
    )


def load_workflow(path: Path) -> WorkflowSpec:
    data = yaml.safe_load(Path(path).read_text())
    if not isinstance(data, dict):
        raise WorkflowSpecError(f"{path}: expected a mapping at the top level")
    return parse_workflow(data, source=str(path))


def load_workflows(directory: Path) -> dict[str, WorkflowSpec]:
    specs: dict[str, WorkflowSpec] = {}
    for path in sorted(Path(directory).glob("*.y*ml")):
        spec = load_workflow(path)
        specs[spec.id] = spec
    return specs
