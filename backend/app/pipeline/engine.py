import logging
import time
from dataclasses import dataclass, field
from typing import Any

from .context import PipelineContext, StepRun
from .runners import get_runner
from .spec import WorkflowSpec

log = logging.getLogger("clozet.pipeline")


class PipelineError(RuntimeError):
    def __init__(self, message: str, runs: list[StepRun]):
        super().__init__(message)
        self.runs = runs


@dataclass
class PipelineResult:
    workflow: str
    image: bytes
    attributes: dict[str, Any]
    runs: list[StepRun] = field(default_factory=list)
    frames: list[tuple[int, bytes]] = field(default_factory=list)


def run_workflow(
    spec: WorkflowSpec, image: bytes, inputs: dict[str, Any] | None = None
) -> PipelineResult:
    """Run every step of every block in order, passing the image along."""
    ctx = PipelineContext(image=image, inputs=dict(inputs or {}))
    runs: list[StepRun] = []
    for block in spec.blocks:
        for step in block.steps:
            started = time.perf_counter()
            try:
                status, note = get_runner(step.kind)(step, ctx)
            except Exception as exc:  # noqa: BLE001 - report which step failed
                runs.append(_run(block.id, step, "failed", started, str(exc)))
                log.exception("Step %s.%s failed", block.id, step.id)
                raise PipelineError(f"{block.name} / {step.id}: {exc}", runs) from exc
            runs.append(_run(block.id, step, status, started, note))
    return PipelineResult(
        workflow=spec.id,
        image=ctx.image,
        attributes=ctx.attributes,
        runs=runs,
        frames=ctx.frames,
    )


def _run(block_id, step, status, started, note) -> StepRun:
    return StepRun(
        block=block_id,
        step=step.id,
        kind=step.kind,
        model=step.model,
        engine=step.engine,
        status=status,
        duration_ms=round((time.perf_counter() - started) * 1000),
        note=note,
    )
