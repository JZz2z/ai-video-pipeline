"""Human-in-the-loop review gate with terminal preview."""

from __future__ import annotations

import asyncio
from pathlib import Path

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.text import Text

from pipeline.core.errors import HumanRejectError

console = Console()


class HumanGate:
    """Pauses pipeline execution, shows preview, waits for human y/n decision."""

    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled

    async def review_text(self, stage: str, title: str, content: str) -> str | None:
        """Show text content for review. Returns None on approve, feedback string on reject."""
        if not self.enabled:
            return None

        console.print()
        console.print(Panel(
            Markdown(content),
            title=f"[bold yellow]🔍 Review: {title}[/]",
            subtitle=f"[dim]Stage: {stage}[/]",
            border_style="yellow",
            expand=True,
        ))
        return await self._ask_decision(stage)

    async def review_images(self, stage: str, title: str, image_paths: list[Path]) -> str | None:
        """Show image file paths for review. Returns None on approve, feedback on reject."""
        if not self.enabled:
            return None

        console.print()
        console.print(Panel(
            Text(f"📎 {len(image_paths)} images generated:"),
            title=f"[bold yellow]🔍 Review: {title}[/]",
            subtitle=f"[dim]Stage: {stage}[/]",
            border_style="yellow",
        ))
        for i, path in enumerate(image_paths):
            console.print(f"  [{i + 1}] {path}")
        console.print()
        console.print("[dim]Open the files above to preview, then decide:[/]")
        return await self._ask_decision(stage)

    async def review_video(self, stage: str, title: str, video_path: Path) -> str | None:
        """Show video file path for review."""
        if not self.enabled:
            return None

        console.print()
        console.print(Panel(
            Text(f"🎬 Video: {video_path}"),
            title=f"[bold yellow]🔍 Review: {title}[/]",
            subtitle=f"[dim]Stage: {stage}[/]",
            border_style="yellow",
        ))
        console.print("[dim]Open the file above to preview, then decide:[/]")
        return await self._ask_decision(stage)

    async def _ask_decision(self, stage: str) -> str | None:
        """Prompt user for y/n/s. Returns None=approved, feedback=rejected."""
        console.print()
        console.print("[bold green]y[/] approve  [bold red]n[/] reject (with feedback)  [bold blue]s[/] skip review")

        loop = asyncio.get_event_loop()
        while True:
            response = await loop.run_in_executor(None, lambda: input("\n> ").strip().lower())

            if response in ("y", "yes"):
                console.print("[green]✓ Approved[/]")
                return None

            if response in ("s", "skip"):
                console.print("[blue]⏭ Skipped[/]")
                return None

            if response in ("n", "no"):
                feedback = await loop.run_in_executor(
                    None, lambda: input("Feedback (what to change): ").strip()
                )
                console.print(f"[red]✗ Rejected: {feedback}[/]")
                return feedback

            console.print("[dim]Please enter y, n, or s[/]")
