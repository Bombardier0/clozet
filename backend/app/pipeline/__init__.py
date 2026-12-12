"""Workflows made of blocks of steps.

A workflow is a list of *blocks* (stages such as "cut out" or "analyse"). Each
block holds *steps*. A step names what it does (``kind``), the model it uses
(``model``) and the engine that runs it (``engine``): a local library such as
rembg, a ComfyUI server, or ``mock`` while the real model is not wired up yet.

Workflows live as YAML files in ``backend/workflows/``.
"""

from .engine import PipelineError, PipelineResult, run_workflow
from .spec import BlockSpec, StepSpec, WorkflowSpec, load_workflow, load_workflows

__all__ = [
    "BlockSpec",
    "PipelineError",
    "PipelineResult",
    "StepSpec",
    "WorkflowSpec",
    "load_workflow",
    "load_workflows",
    "run_workflow",
]
