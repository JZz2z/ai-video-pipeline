"""Script stage — adversarial copywriting with human gate."""

from __future__ import annotations

from rich.console import Console

from pipeline.agents.copywriter import CopywriterAgent
from pipeline.agents.human_gate import HumanGate
from pipeline.agents.reviewer import ReviewerAgent
from pipeline.core.models import Project, StageResult, StageStatus
from pipeline.providers.base import LLMProvider
from pipeline.stages.base import BaseStage

console = Console()


class ScriptStage(BaseStage):
    name = "script"

    def __init__(
        self,
        llm: LLMProvider,
        max_rounds: int = 5,
        quality_threshold: float = 0.8,
        human_gate: HumanGate | None = None,
    ) -> None:
        super().__init__(human_gate=human_gate)
        self.copywriter = CopywriterAgent(llm=llm)
        self.reviewer = ReviewerAgent(llm=llm)
        self.max_rounds = max_rounds
        self.quality_threshold = quality_threshold

    async def run(self, project: Project) -> StageResult:
        console.print("\n[bold cyan]═══ Stage: Script (Adversarial Polish) ═══[/]")

        draft = ""
        feedback = ""
        score = 0.0

        for round_num in range(1, self.max_rounds + 1):
            console.print(f"\n[dim]Round {round_num}/{self.max_rounds}[/]")

            # Copywriter writes/revises
            write_result = await self.copywriter.run(
                project,
                previous_draft=draft,
                feedback=feedback,
            )
            draft = write_result["script"]
            console.print(f"[green]✎ Draft written ({len(draft)} chars)[/]")

            # Reviewer evaluates
            review_result = await self.reviewer.run(project, script=draft)
            score = review_result.get("score", 0)
            feedback = review_result.get("feedback", "")
            console.print(f"[yellow]★ Score: {score:.2f} | {feedback}[/]")

            if score >= self.quality_threshold:
                console.print(f"[green]✓ Quality threshold reached at round {round_num}[/]")
                break

        # Human gate
        rejection = await self.human_gate.review_text(
            stage=self.name,
            title="Final Script",
            content=draft,
        )

        if rejection:
            # Re-run with human feedback
            write_result = await self.copywriter.run(
                project,
                previous_draft=draft,
                feedback=rejection,
            )
            draft = write_result["script"]

        project.script = draft
        return StageResult(
            stage_name=self.name,
            status=StageStatus.COMPLETED,
            message=f"Script finalized (score: {score:.2f})",
            data={"script": draft, "score": score},
        )

    def restore_from_checkpoint(self, project: Project, data: dict) -> None:
        project.script = data.get("script", "")
