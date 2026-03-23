"""Human-in-the-loop review gate with terminal preview."""

from __future__ import annotations

import asyncio
from pathlib import Path

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.text import Text

from pipeline.preview.renderer import ImageRenderer, PreviewMode

console = Console()


class HumanGate:
    """Pauses pipeline execution, shows preview, waits for human y/n decision."""

    def __init__(
        self,
        enabled: bool = True,
        preview_mode: PreviewMode = PreviewMode.AUTO,
        preview_width: int = 60,
    ) -> None:
        self.enabled = enabled
        self.renderer = ImageRenderer(mode=preview_mode, width=preview_width)

    async def review_text(self, stage: str, title: str, content: str) -> str | None:
        """Show text content for review. Returns None on approve, feedback string on reject."""
        if not self.enabled:
            return None

        console.print()
        console.print(Panel(
            Markdown(content),
            title=f"[bold yellow]Review: {title}[/]",
            subtitle=f"[dim]Stage: {stage}[/]",
            border_style="yellow",
            expand=True,
        ))
        return await self._ask_decision(stage)

    async def review_images(self, stage: str, title: str, image_paths: list[Path]) -> str | None:
        """Show images inline in the terminal for review."""
        if not self.enabled:
            return None

        console.print()
        console.print(Panel(
            Text(f"{len(image_paths)} images to review"),
            title=f"[bold yellow]Review: {title}[/]",
            subtitle=f"[dim]Stage: {stage} | Preview: {self.renderer.mode.value}[/]",
            border_style="yellow",
        ))

        labels = [f"[{i + 1}/{len(image_paths)}] {p.name}" for i, p in enumerate(image_paths)]
        self.renderer.render_grid(image_paths, labels=labels)

        return await self._ask_decision(stage)

    async def review_video(self, stage: str, title: str, video_path: Path) -> str | None:
        """Show video thumbnail or open in external player."""
        if not self.enabled:
            return None

        console.print()

        # Try to extract a thumbnail frame from the video
        thumbnail = await self._extract_thumbnail(video_path)
        if thumbnail and thumbnail.exists():
            console.print(Panel(
                Text(f"Video: {video_path.name} (thumbnail below)"),
                title=f"[bold yellow]Review: {title}[/]",
                subtitle=f"[dim]Stage: {stage}[/]",
                border_style="yellow",
            ))
            self.renderer.render(thumbnail, label="Video thumbnail (frame at 1s)")
        else:
            console.print(Panel(
                Text(f"Video: {video_path}"),
                title=f"[bold yellow]Review: {title}[/]",
                subtitle=f"[dim]Stage: {stage}[/]",
                border_style="yellow",
            ))
            console.print(f"[dim]  Open to preview: {video_path.resolve()}[/]")

        console.print(f"\n[dim]  o = open in external player[/]")
        return await self._ask_decision(stage, allow_open=video_path)

    async def _extract_thumbnail(self, video_path: Path) -> Path | None:
        """Extract a single frame from a video using FFmpeg."""
        import shutil
        if not shutil.which("ffmpeg"):
            return None

        thumb_path = video_path.parent / f".thumb_{video_path.stem}.png"
        try:
            proc = await asyncio.create_subprocess_exec(
                "ffmpeg", "-y", "-i", str(video_path),
                "-ss", "1", "-frames:v", "1",
                str(thumb_path),
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )
            await proc.communicate()
            if proc.returncode == 0 and thumb_path.exists():
                return thumb_path
        except Exception:
            pass
        return None

    async def _ask_decision(self, stage: str, allow_open: Path | None = None) -> str | None:
        """Prompt user for y/n/s. Returns None=approved, feedback=rejected."""
        console.print()
        options = "[bold green]y[/] approve  [bold red]n[/] reject (with feedback)  [bold blue]s[/] skip"
        if allow_open:
            options += "  [bold magenta]o[/] open"
        console.print(options)

        loop = asyncio.get_event_loop()
        while True:
            response = await loop.run_in_executor(None, lambda: input("\n> ").strip().lower())

            if response in ("y", "yes"):
                console.print("[green]Approved[/]")
                return None

            if response in ("s", "skip"):
                console.print("[blue]Skipped[/]")
                return None

            if response in ("o", "open") and allow_open:
                self.renderer.mode = PreviewMode.EXTERNAL
                self.renderer.render(allow_open)
                self.renderer = ImageRenderer(width=self.renderer.width)  # reset to auto
                continue

            if response in ("n", "no"):
                feedback = await loop.run_in_executor(
                    None, lambda: input("Feedback (what to change): ").strip()
                )
                console.print(f"[red]Rejected: {feedback}[/]")
                return feedback

            console.print("[dim]Please enter y, n, or s[/]")
