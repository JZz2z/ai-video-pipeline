"""Base stage — pipeline stages orchestrate agents and human gates."""

from __future__ import annotations

from abc import ABC, abstractmethod

from pipeline.agents.human_gate import HumanGate
from pipeline.core.checkpoint import Checkpoint
from pipeline.core.models import Project, StageResult, StageStatus


class BaseStage(ABC):
    """Base class for all pipeline stages."""

    name: str = "base"

    def __init__(self, human_gate: HumanGate | None = None) -> None:
        self.human_gate = human_gate or HumanGate(enabled=False)

    async def execute(self, project: Project, checkpoint: Checkpoint) -> StageResult:
        """Run the stage with checkpoint support.

        If the stage was previously completed, skip it and load from checkpoint.
        Otherwise, run the stage, save checkpoint, and return result.
        """
        # Check for resume
        if checkpoint.is_stage_completed(self.name):
            saved = checkpoint.load_stage_data(self.name)
            if saved:
                self.restore_from_checkpoint(project, saved)
                return StageResult(
                    stage_name=self.name,
                    status=StageStatus.COMPLETED,
                    message="Restored from checkpoint",
                    data=saved,
                )

        # Run the stage
        checkpoint.save_state(self.name, StageStatus.IN_PROGRESS)
        result = await self.run(project)

        # Save checkpoint on success
        if result.status == StageStatus.COMPLETED:
            checkpoint.save_stage_data(self.name, result.data)
            checkpoint.save_state(self.name, StageStatus.COMPLETED)

        return result

    @abstractmethod
    async def run(self, project: Project) -> StageResult:
        """Implement stage logic. Called by execute()."""
        ...

    def restore_from_checkpoint(self, project: Project, data: dict) -> None:
        """Override to restore project state from checkpoint data."""
        pass
