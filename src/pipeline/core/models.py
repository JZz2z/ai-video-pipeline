"""Core data models — zero external dependencies beyond pydantic."""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from pathlib import Path

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class AssetType(str, Enum):
    IMAGE = "image"
    VIDEO = "video"
    AUDIO = "audio"
    TEXT = "text"
    SUBTITLE = "subtitle"


class FrameRole(str, Enum):
    HEAD = "head"
    TAIL = "tail"
    KEY = "key"


class SceneStatus(str, Enum):
    PENDING = "pending"
    KEYFRAMES_GENERATED = "keyframes_generated"
    KEYFRAMES_APPROVED = "keyframes_approved"
    VIDEO_GENERATED = "video_generated"
    COMPLETED = "completed"


class StageStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    AWAITING_HUMAN = "awaiting_human"
    COMPLETED = "completed"
    FAILED = "failed"


# ---------------------------------------------------------------------------
# Asset — any generated file (image, video, audio, text)
# ---------------------------------------------------------------------------

class Asset(BaseModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    type: AssetType
    path: Path
    metadata: dict = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Style — visual/tonal consistency spec
# ---------------------------------------------------------------------------

class Style(BaseModel):
    name: str = "default"
    art_style: str = ""
    color_palette: dict = Field(default_factory=dict)
    aspect_ratio: str = "16:9"
    mood: str = ""
    lighting: str = ""
    camera: str = ""
    prompt_suffix: str = ""
    negative_prompt: str = ""
    reference_image: Asset | None = None

    def to_prompt_fragment(self) -> str:
        parts = [self.art_style, self.mood, self.lighting, self.camera, self.prompt_suffix]
        return ", ".join(p for p in parts if p)


# ---------------------------------------------------------------------------
# Frame — a single keyframe within a scene
# ---------------------------------------------------------------------------

class Frame(BaseModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    role: FrameRole
    prompt: str = ""
    asset: Asset | None = None
    timestamp_ms: int = 0


# ---------------------------------------------------------------------------
# Scene — one storyboard segment
# ---------------------------------------------------------------------------

class Scene(BaseModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    index: int
    description: str = ""
    narration: str = ""
    visual_prompt: str = ""
    duration_ms: int = 0
    status: SceneStatus = SceneStatus.PENDING
    frames: list[Frame] = Field(default_factory=list)
    clip: Asset | None = None
    audio: Asset | None = None

    @property
    def frame_head(self) -> Frame | None:
        return next((f for f in self.frames if f.role == FrameRole.HEAD), None)

    @property
    def frame_tail(self) -> Frame | None:
        return next((f for f in self.frames if f.role == FrameRole.TAIL), None)


# ---------------------------------------------------------------------------
# Project — top-level container
# ---------------------------------------------------------------------------

class Project(BaseModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    topic: str
    created_at: datetime = Field(default_factory=datetime.now)
    style: Style = Field(default_factory=Style)
    script: str = ""
    scenes: list[Scene] = Field(default_factory=list)
    output_dir: Path = Path("./output")
    final_video: Asset | None = None

    def project_dir(self) -> Path:
        return self.output_dir / self.id

    def assets_dir(self) -> Path:
        return self.project_dir() / "assets"

    def checkpoint_dir(self) -> Path:
        return self.project_dir() / "checkpoints"


# ---------------------------------------------------------------------------
# StageResult — what a stage returns
# ---------------------------------------------------------------------------

class StageResult(BaseModel):
    stage_name: str
    status: StageStatus
    message: str = ""
    data: dict = Field(default_factory=dict)
