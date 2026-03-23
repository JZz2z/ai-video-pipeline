"""Checkpoint system for pipeline state persistence and resume."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from pipeline.core.errors import CheckpointError
from pipeline.core.models import Project, StageStatus


class Checkpoint:
    """Manages saving/loading pipeline state to disk for resume capability."""

    def __init__(self, project: Project) -> None:
        self.project = project
        self._state_file = project.project_dir() / "state.json"
        self._checkpoint_dir = project.checkpoint_dir()

    def init_dirs(self) -> None:
        self.project.project_dir().mkdir(parents=True, exist_ok=True)
        self._checkpoint_dir.mkdir(parents=True, exist_ok=True)
        self.project.assets_dir().mkdir(parents=True, exist_ok=True)
        for subdir in ("keyframes", "clips", "audio", "final"):
            (self.project.assets_dir() / subdir).mkdir(exist_ok=True)

    # -- State management ---------------------------------------------------

    def save_state(self, current_stage: str, status: StageStatus) -> None:
        state = {
            "project_id": self.project.id,
            "topic": self.project.topic,
            "current_stage": current_stage,
            "status": status.value,
            "updated_at": datetime.now().isoformat(),
        }
        if self._state_file.exists():
            existing = json.loads(self._state_file.read_text())
            state["created_at"] = existing.get("created_at", state["updated_at"])
            state["completed_stages"] = existing.get("completed_stages", [])
        else:
            state["created_at"] = state["updated_at"]
            state["completed_stages"] = []

        if status == StageStatus.COMPLETED:
            if current_stage not in state["completed_stages"]:
                state["completed_stages"].append(current_stage)

        self._state_file.write_text(json.dumps(state, indent=2, ensure_ascii=False))

    def load_state(self) -> dict | None:
        if not self._state_file.exists():
            return None
        try:
            return json.loads(self._state_file.read_text())
        except (json.JSONDecodeError, OSError) as e:
            raise CheckpointError(f"Failed to load state: {e}") from e

    def is_stage_completed(self, stage_name: str) -> bool:
        state = self.load_state()
        if state is None:
            return False
        return stage_name in state.get("completed_stages", [])

    # -- Stage data persistence ---------------------------------------------

    def save_stage_data(self, stage_name: str, data: dict) -> None:
        path = self._checkpoint_dir / f"{stage_name}.json"
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False, default=str))

    def load_stage_data(self, stage_name: str) -> dict | None:
        path = self._checkpoint_dir / f"{stage_name}.json"
        if not path.exists():
            return None
        try:
            return json.loads(path.read_text())
        except (json.JSONDecodeError, OSError) as e:
            raise CheckpointError(f"Failed to load {stage_name} checkpoint: {e}") from e

    # -- Scene-level checkpoints --------------------------------------------

    def save_scene_data(self, scene_id: str, data: dict) -> None:
        scene_dir = self._checkpoint_dir / "visual"
        scene_dir.mkdir(exist_ok=True)
        path = scene_dir / f"{scene_id}.json"
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False, default=str))

    def load_scene_data(self, scene_id: str) -> dict | None:
        path = self._checkpoint_dir / "visual" / f"{scene_id}.json"
        if not path.exists():
            return None
        try:
            return json.loads(path.read_text())
        except (json.JSONDecodeError, OSError):
            return None
