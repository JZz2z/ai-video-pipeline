"""Mock TTS provider for testing pipeline flow."""

from __future__ import annotations

from pathlib import Path

from pipeline.core.models import Asset, AssetType


class MockTTSProvider:
    """Returns placeholder audio asset references."""

    def __init__(self, output_dir: Path = Path("./output")) -> None:
        self._output_dir = output_dir

    async def synthesize(
        self,
        text: str,
        voice: str = "default",
        speed: float = 1.0,
    ) -> Asset:
        audio_dir = self._output_dir / "assets" / "audio"
        audio_dir.mkdir(parents=True, exist_ok=True)

        import hashlib
        name = hashlib.md5(text.encode()).hexdigest()[:10]
        path = audio_dir / f"mock_{name}.mp3"
        path.write_text(f"[mock audio: {text[:60]}]")
        return Asset(
            type=AssetType.AUDIO,
            path=path,
            metadata={"text": text, "voice": voice},
        )
