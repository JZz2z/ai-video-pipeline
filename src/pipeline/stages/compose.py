"""Compose stage — final video assembly."""

from __future__ import annotations

from rich.console import Console

from pipeline.agents.composer import ComposerAgent
from pipeline.agents.human_gate import HumanGate
from pipeline.core.models import Project, StageResult, StageStatus
from pipeline.stages.base import BaseStage

console = Console()


class ComposeStage(BaseStage):
    name = "compose"

    def __init__(self, human_gate: HumanGate | None = None) -> None:
        super().__init__(human_gate=human_gate)
        self.composer = ComposerAgent()

    async def run(self, project: Project) -> StageResult:
        console.print("\n[bold cyan]═══ Stage: Final Composition ═══[/]")

        result = await self.composer.run(project)
        output_path = result.get("output", "")
        console.print(f"[green]✓ Video composed: {output_path}[/]")

        # Human gate: final review
        if project.final_video:
            rejection = await self.human_gate.review_video(
                stage=self.name,
                title="Final Video",
                video_path=project.final_video.path,
            )
            if rejection:
                console.print(f"[yellow]Final feedback: {rejection}[/]")
                # TODO: re-compose with adjustments

        return StageResult(
            stage_name=self.name,
            status=StageStatus.COMPLETED,
            message=f"Output: {output_path}",
            data=result,
        )
