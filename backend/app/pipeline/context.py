from dataclasses import dataclass, field
from typing import Any


@dataclass
class StepRun:
    block: str
    step: str
    kind: str
    model: str
    engine: str
    status: str  # "ok", "mocked" or "failed"
    duration_ms: int
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


@dataclass
class PipelineContext:
    """What flows from one step to the next."""

    image: bytes
    attributes: dict[str, Any] = field(default_factory=dict)
