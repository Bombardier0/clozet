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
    # Extra inputs a workflow needs besides the image, e.g. the garments to
    # dress a model in. Read-only for steps.
    inputs: dict[str, Any] = field(default_factory=dict)
    # Extra output images, e.g. the frames of a 360 degree turn, as
    # ``(angle, image bytes)`` pairs.
    frames: list[tuple[int, bytes]] = field(default_factory=list)
