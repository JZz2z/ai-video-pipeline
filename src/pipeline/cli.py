"""CLI entry point — run or resume the video pipeline."""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

import yaml
from rich.console import Console

from pipeline.pipeline import Pipeline

console = Console()


def load_config(config_path: str | None) -> dict:
    if config_path:
        path = Path(config_path)
        if path.exists():
            return yaml.safe_load(path.read_text())
        console.print(f"[red]Config not found: {config_path}[/]")
        sys.exit(1)
    return {}


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="vidpipe",
        description="AI Video Pipeline — topic in, video out",
    )
    subparsers = parser.add_subparsers(dest="command")

    # -- run command --
    run_parser = subparsers.add_parser("run", help="Start a new video project")
    run_parser.add_argument("topic", help="Video topic / idea")
    run_parser.add_argument("-c", "--config", help="Path to config YAML")
    run_parser.add_argument("--no-gates", action="store_true", help="Skip all human review gates")

    # -- resume command --
    resume_parser = subparsers.add_parser("resume", help="Resume an interrupted project")
    resume_parser.add_argument("project_id", help="Project ID to resume")
    resume_parser.add_argument("-c", "--config", help="Path to config YAML")

    # -- list command --
    subparsers.add_parser("list", help="List existing projects")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(0)

    if args.command == "list":
        _list_projects()
        return

    config = load_config(getattr(args, "config", None))

    if args.command == "run":
        if getattr(args, "no_gates", False):
            config.setdefault("pipeline", {}).setdefault("human_gates", {})
            for gate in ("script", "storyboard", "visual", "audio", "compose"):
                config["pipeline"]["human_gates"][gate] = False

        pipe = Pipeline(config=config if config else None)
        asyncio.run(pipe.run(args.topic))

    elif args.command == "resume":
        pipe = Pipeline(config=config if config else None)
        asyncio.run(pipe.resume(args.project_id))


def _list_projects() -> None:
    output_dir = Path("./output")
    if not output_dir.exists():
        console.print("[dim]No projects yet.[/]")
        return

    import json
    for state_file in sorted(output_dir.glob("*/state.json")):
        state = json.loads(state_file.read_text())
        status_icon = "✓" if "compose" in state.get("completed_stages", []) else "…"
        console.print(
            f"  {status_icon} {state_file.parent.name}  "
            f"[dim]{state.get('topic', '?')[:50]}  "
            f"stage: {state.get('current_stage', '?')}[/]"
        )


if __name__ == "__main__":
    main()
