"""Storyboard stage — director decomposes script into scenes + style anchor."""

from __future__ import annotations

from pathlib import Path

from rich.console import Console

from pipeline.agents.director import DirectorAgent
from pipeline.agents.human_gate import HumanGate
from pipeline.core.models import Asset, Frame, Project, Scene, StageResult, StageStatus, Style
from pipeline.providers.base import ImageProvider, LLMProvider
from pipeline.stages.base import BaseStage

console = Console()


class StoryboardStage(BaseStage):
    name = "storyboard"

    def __init__(
        self,
        llm: LLMProvider,
        image: ImageProvider,
        human_gate: HumanGate | None = None,
    ) -> None:
        super().__init__(human_gate=human_gate)
        self.director = DirectorAgent(llm=llm, image=image)

    async def run(self, project: Project) -> StageResult:
        console.print("\n[bold cyan]═══ Stage: Storyboard ═══[/]")

        # Step 1: Decompose script into scenes
        scenes = await self.director.decompose_storyboard(project)
        project.scenes = scenes
        console.print(f"[green]✓ {len(scenes)} scenes created[/]")

        # Show storyboard for review
        storyboard_text = self._format_storyboard(scenes)
        rejection = await self.human_gate.review_text(
            stage=self.name,
            title="Storyboard",
            content=storyboard_text,
        )
        if rejection:
            # TODO: re-decompose with feedback
            console.print(f"[yellow]Feedback noted: {rejection}[/]")

        # Step 2: Generate style anchor from first scene
        console.print("[dim]Generating style anchor from Scene 1...[/]")
        anchor_frame = await self.director.generate_style_anchor(project)
        project.style.reference_image = anchor_frame.asset

        # Show style anchor for review
        if anchor_frame.asset:
            anchor_rejection = await self.human_gate.review_images(
                stage=self.name,
                title="Style Anchor (Scene 1 Keyframe)",
                image_paths=[anchor_frame.asset.path],
            )
            if anchor_rejection:
                console.print(f"[yellow]Style anchor feedback: {anchor_rejection}[/]")
                # TODO: regenerate with feedback

        console.print("[green]✓ Style anchor set[/]")

        return StageResult(
            stage_name=self.name,
            status=StageStatus.COMPLETED,
            message=f"{len(scenes)} scenes, style anchor generated",
            data={
                "scenes": [s.model_dump() for s in scenes],
                "style_anchor": str(anchor_frame.asset.path) if anchor_frame.asset else None,
            },
        )

    def restore_from_checkpoint(self, project: Project, data: dict) -> None:
        scenes_data = data.get("scenes", [])
        project.scenes = [Scene.model_validate(s) for s in scenes_data]
        anchor_path = data.get("style_anchor")
        if anchor_path:
            from pipeline.core.models import AssetType
            project.style.reference_image = Asset(
                type=AssetType.IMAGE, path=Path(anchor_path)
            )

    def _format_storyboard(self, scenes: list[Scene]) -> str:
        lines = []
        for s in scenes:
            lines.append(f"### Scene {s.index}")
            lines.append(f"**画面**: {s.description}")
            lines.append(f"**旁白**: {s.narration}")
            lines.append(f"**时长**: {s.duration_ms / 1000:.1f}s")
            lines.append(f"**Prompt**: `{s.visual_prompt}`")
            lines.append("")
        total = sum(s.duration_ms for s in scenes)
        lines.append(f"---\n**总时长**: {total / 1000:.1f}s ({len(scenes)} scenes)")
        return "\n".join(lines)
