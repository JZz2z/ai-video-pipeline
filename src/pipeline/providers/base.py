"""Provider interfaces — all AI services implement these protocols."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from pipeline.core.models import Asset, Style


@runtime_checkable
class LLMProvider(Protocol):
    """Text generation (scripts, reviews, scene descriptions)."""

    async def generate(
        self,
        prompt: str,
        system_prompt: str = "",
        temperature: float = 0.7,
        max_tokens: int = 4096,
    ) -> str: ...


@runtime_checkable
class ImageProvider(Protocol):
    """Image generation — text2img and img2img with style reference."""

    async def text2img(
        self,
        prompt: str,
        style: Style,
        width: int = 1920,
        height: int = 1080,
    ) -> Asset: ...

    async def img2img(
        self,
        prompt: str,
        reference: Asset,
        style: Style,
        strength: float = 0.7,
    ) -> Asset: ...


@runtime_checkable
class VideoProvider(Protocol):
    """Video generation — image to video."""

    async def img2vid(
        self,
        image: Asset,
        prompt: str,
        duration_ms: int = 5000,
        style: Style | None = None,
    ) -> Asset: ...


@runtime_checkable
class TTSProvider(Protocol):
    """Text to speech."""

    async def synthesize(
        self,
        text: str,
        voice: str = "default",
        speed: float = 1.0,
    ) -> Asset: ...
