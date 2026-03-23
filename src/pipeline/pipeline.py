"""Pipeline — orchestrates all stages with checkpoint/resume support."""

from __future__ import annotations

from pathlib import Path

import yaml
from rich.console import Console

from pipeline.agents.human_gate import HumanGate
from pipeline.preview.renderer import PreviewMode
from pipeline.core.checkpoint import Checkpoint
from pipeline.core.models import Project, Style
from pipeline.providers.llm.mock import MockLLMProvider
from pipeline.providers.image.mock import MockImageProvider
from pipeline.providers.video.mock import MockVideoProvider
from pipeline.providers.tts.mock import MockTTSProvider
from pipeline.stages.audio import AudioStage
from pipeline.stages.compose import ComposeStage
from pipeline.stages.script import ScriptStage
from pipeline.stages.storyboard import StoryboardStage
from pipeline.stages.visual import VisualStage

console = Console()


class Pipeline:
    """Main pipeline runner — wires up providers, stages, and checkpoint system."""

    def __init__(self, config: dict | None = None) -> None:
        self.config = config or self._load_default_config()
        self._init_providers()

    def _load_default_config(self) -> dict:
        config_path = Path(__file__).parent.parent.parent / "config" / "default.yaml"
        if config_path.exists():
            return yaml.safe_load(config_path.read_text())
        return {
            "project": {"output_dir": "./output"},
            "pipeline": {
                "human_gates": {"script": True, "storyboard": True, "visual": True, "audio": False, "compose": True},
                "copy_polish": {"max_rounds": 5, "quality_threshold": 0.8},
                "scene_parallel": {"max_workers": 4},
            },
            "providers": {"llm": "mock", "image": "mock", "video": "mock", "tts": "mock"},
        }

    def _init_providers(self) -> None:
        output_dir = Path(self.config.get("project", {}).get("output_dir", "./output"))

        # TODO: resolve real providers from config. For now, use mocks.
        self.llm = MockLLMProvider()
        self.image = MockImageProvider(output_dir=output_dir)
        self.video = MockVideoProvider(output_dir=output_dir)
        self.tts = MockTTSProvider(output_dir=output_dir)

    def _make_gate(self, stage_name: str) -> HumanGate:
        gates = self.config.get("pipeline", {}).get("human_gates", {})
        preview_cfg = self.config.get("pipeline", {}).get("preview", {})
        enabled = gates.get(stage_name, True)
        mode_str = preview_cfg.get("mode", "auto")
        try:
            mode = PreviewMode(mode_str)
        except ValueError:
            mode = PreviewMode.AUTO
        return HumanGate(
            enabled=enabled,
            preview_mode=mode,
            preview_width=preview_cfg.get("width", 60),
        )

    def _load_style(self) -> Style:
        style_name = self.config.get("style", {}).get("preset", "default")
        style_path = Path(__file__).parent.parent.parent / "config" / "styles" / f"{style_name}.yaml"
        if style_path.exists():
            data = yaml.safe_load(style_path.read_text())
            return Style(
                name=data.get("name", style_name),
                art_style=data.get("art_style", ""),
                color_palette=data.get("color_palette", {}),
                aspect_ratio=data.get("aspect_ratio", "16:9"),
                mood=data.get("mood", ""),
                lighting=data.get("lighting", ""),
                camera=data.get("camera", ""),
                prompt_suffix=data.get("prompt_suffix", ""),
                negative_prompt=data.get("negative_prompt", ""),
            )
        return Style(name=style_name)

    def _build_stages(self) -> list:
        polish = self.config.get("pipeline", {}).get("copy_polish", {})
        parallel = self.config.get("pipeline", {}).get("scene_parallel", {})

        return [
            ScriptStage(
                llm=self.llm,
                max_rounds=polish.get("max_rounds", 5),
                quality_threshold=polish.get("quality_threshold", 0.8),
                human_gate=self._make_gate("script"),
            ),
            StoryboardStage(
                llm=self.llm,
                image=self.image,
                human_gate=self._make_gate("storyboard"),
            ),
            VisualStage(
                image=self.image,
                video=self.video,
                max_workers=parallel.get("max_workers", 4),
                human_gate=self._make_gate("visual"),
            ),
            AudioStage(
                tts=self.tts,
                human_gate=self._make_gate("audio"),
            ),
            ComposeStage(
                human_gate=self._make_gate("compose"),
            ),
        ]

    async def run(self, topic: str, project_id: str | None = None) -> Project:
        """Run the full pipeline for a given topic."""
        output_dir = Path(self.config.get("project", {}).get("output_dir", "./output"))

        project = Project(
            topic=topic,
            style=self._load_style(),
            output_dir=output_dir,
        )
        if project_id:
            project.id = project_id

        checkpoint = Checkpoint(project)
        checkpoint.init_dirs()

        console.print(f"\n[bold magenta]▶ Pipeline started[/]")
        console.print(f"  Topic: {topic}")
        console.print(f"  Project: {project.id}")
        console.print(f"  Output: {project.project_dir()}")

        stages = self._build_stages()

        for stage in stages:
            result = await stage.execute(project, checkpoint)
            console.print(f"\n[dim]Stage '{stage.name}' → {result.status.value}: {result.message}[/]")

        console.print(f"\n[bold green]✓ Pipeline complete![/]")
        if project.final_video:
            console.print(f"  Output: {project.final_video.path}")

        return project

    async def resume(self, project_id: str) -> Project:
        """Resume a previously interrupted pipeline run."""
        output_dir = Path(self.config.get("project", {}).get("output_dir", "./output"))

        # Load state to get topic
        state_file = output_dir / project_id / "state.json"
        if not state_file.exists():
            raise FileNotFoundError(f"No project found: {project_id}")

        import json
        state = json.loads(state_file.read_text())
        topic = state.get("topic", "")

        console.print(f"\n[bold yellow]⟳ Resuming project {project_id}[/]")
        console.print(f"  Last stage: {state.get('current_stage', '?')}")
        console.print(f"  Completed: {state.get('completed_stages', [])}")

        return await self.run(topic, project_id=project_id)
