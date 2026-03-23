"""Audio stage — TTS narration for all scenes."""

from __future__ import annotations

from rich.console import Console

from pipeline.agents.audio import AudioAgent
from pipeline.agents.human_gate import HumanGate
from pipeline.core.models import Project, StageResult, StageStatus
from pipeline.providers.base import TTSProvider
from pipeline.stages.base import BaseStage

console = Console()


class AudioStage(BaseStage):
    name = "audio"

    def __init__(
        self,
        tts: TTSProvider,
        human_gate: HumanGate | None = None,
    ) -> None:
        super().__init__(human_gate=human_gate)
        self.audio_agent = AudioAgent(tts=tts)

    async def run(self, project: Project) -> StageResult:
        console.print("\n[bold cyan]═══ Stage: Audio Generation ═══[/]")

        result = await self.audio_agent.run(project)
        audio_count = len(result.get("audio_assets", []))
        console.print(f"[green]✓ {audio_count} audio tracks generated[/]")

        # Human gate
        audio_paths = [s.audio.path for s in project.scenes if s.audio]
        if audio_paths:
            rejection = await self.human_gate.review_images(
                stage=self.name,
                title=f"Audio Tracks ({len(audio_paths)} files)",
                image_paths=audio_paths,
            )
            if rejection:
                console.print(f"[yellow]Audio feedback: {rejection}[/]")

        return StageResult(
            stage_name=self.name,
            status=StageStatus.COMPLETED,
            message=f"{audio_count} audio tracks",
            data=result,
        )
