"""Visual stage — parallel scene agents generate keyframes + video clips."""

from __future__ import annotations

import asyncio
from pathlib import Path

from rich.console import Console

from pipeline.agents.human_gate import HumanGate
from pipeline.agents.scene import SceneAgent
from pipeline.core.models import Project, SceneStatus, StageResult, StageStatus
from pipeline.providers.base import ImageProvider, VideoProvider
from pipeline.stages.base import BaseStage

console = Console()


class VisualStage(BaseStage):
    name = "visual"

    def __init__(
        self,
        image: ImageProvider,
        video: VideoProvider,
        max_workers: int = 4,
        human_gate: HumanGate | None = None,
    ) -> None:
        super().__init__(human_gate=human_gate)
        self.image = image
        self.video = video
        self.max_workers = max_workers

    async def run(self, project: Project) -> StageResult:
        console.print("\n[bold cyan]═══ Stage: Visual Generation ═══[/]")
        console.print(f"[dim]Processing {len(project.scenes)} scenes (max {self.max_workers} parallel)[/]")

        # Phase 1: Generate keyframes sequentially (for frame head/tail continuity)
        # Scene N's head depends on Scene N-1's tail, so keyframes must be sequential
        console.print("\n[dim]Phase 1: Generating keyframes (sequential for continuity)...[/]")

        for i, scene in enumerate(project.scenes):
            agent = SceneAgent(image=self.image, video=self.video)
            prev_tail = None
            if i > 0:
                prev_tail = project.scenes[i - 1].frame_tail

            frames = await agent.generate_keyframes(scene, project, prev_tail)
            scene.frames = frames
            scene.status = SceneStatus.KEYFRAMES_GENERATED
            console.print(f"  [green]✓ Scene {i} keyframes ready[/]")

        # Human gate: review all keyframes
        image_paths = []
        for scene in project.scenes:
            for frame in scene.frames:
                if frame.asset:
                    image_paths.append(frame.asset.path)

        rejection = await self.human_gate.review_images(
            stage=self.name,
            title=f"All Keyframes ({len(image_paths)} images)",
            image_paths=image_paths,
        )
        if rejection:
            console.print(f"[yellow]Keyframe feedback: {rejection}[/]")
            # TODO: regenerate specific scenes based on feedback

        # Phase 2: Generate video clips in parallel
        console.print(f"\n[dim]Phase 2: Generating video clips (parallel)...[/]")

        semaphore = asyncio.Semaphore(self.max_workers)

        async def generate_clip(scene_index: int) -> None:
            async with semaphore:
                agent = SceneAgent(image=self.image, video=self.video)
                scene = project.scenes[scene_index]
                clip = await agent.generate_video(scene, project)
                scene.clip = clip
                scene.status = SceneStatus.VIDEO_GENERATED
                console.print(f"  [green]✓ Scene {scene_index} clip ready[/]")

        tasks = [generate_clip(i) for i in range(len(project.scenes))]
        await asyncio.gather(*tasks)

        # Human gate: review clips
        clip_paths = [s.clip.path for s in project.scenes if s.clip]
        if clip_paths:
            clip_rejection = await self.human_gate.review_images(
                stage=self.name,
                title=f"All Video Clips ({len(clip_paths)} clips)",
                image_paths=clip_paths,
            )
            if clip_rejection:
                console.print(f"[yellow]Clip feedback: {clip_rejection}[/]")

        console.print(f"[green]✓ All {len(project.scenes)} scenes generated[/]")

        return StageResult(
            stage_name=self.name,
            status=StageStatus.COMPLETED,
            message=f"{len(project.scenes)} scenes generated",
            data={
                "scenes": [
                    {
                        "index": s.index,
                        "status": s.status.value,
                        "clip": str(s.clip.path) if s.clip else None,
                        "frames": [
                            {"role": f.role.value, "path": str(f.asset.path) if f.asset else None}
                            for f in s.frames
                        ],
                    }
                    for s in project.scenes
                ]
            },
        )
