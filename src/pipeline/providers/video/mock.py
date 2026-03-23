"""Mock video provider for testing pipeline flow."""

from __future__ import annotations

from pathlib import Path

from pipeline.core.models import Asset, AssetType, Style


class MockVideoProvider:
    """Returns placeholder video asset references."""

    def __init__(self, output_dir: Path = Path("./output")) -> None:
        self._output_dir = output_dir

    async def img2vid(
        self,
        image: Asset,
        prompt: str,
        duration_ms: int = 5000,
        style: Style | None = None,
    ) -> Asset:
        clip_dir = self._output_dir / "assets" / "clips"
        clip_dir.mkdir(parents=True, exist_ok=True)

        import hashlib
        name = hashlib.md5(prompt.encode()).hexdigest()[:10]
        path = clip_dir / f"mock_{name}.mp4"
        path.write_text(f"[mock video: {prompt[:60]}]")
        return Asset(
            type=AssetType.VIDEO,
            path=path,
            metadata={"prompt": prompt, "duration_ms": duration_ms},
        )
