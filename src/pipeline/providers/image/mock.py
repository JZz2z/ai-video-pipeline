"""Mock image provider for testing pipeline flow."""

from __future__ import annotations

from pathlib import Path

from pipeline.core.models import Asset, AssetType, Style


class MockImageProvider:
    """Generates placeholder images (1x1 PNG) for pipeline testing."""

    def __init__(self, output_dir: Path = Path("./output")) -> None:
        self._output_dir = output_dir

    async def text2img(
        self,
        prompt: str,
        style: Style,
        width: int = 1920,
        height: int = 1080,
    ) -> Asset:
        path = self._make_placeholder(prompt)
        return Asset(type=AssetType.IMAGE, path=path, metadata={"prompt": prompt})

    async def img2img(
        self,
        prompt: str,
        reference: Asset,
        style: Style,
        strength: float = 0.7,
    ) -> Asset:
        path = self._make_placeholder(prompt)
        return Asset(
            type=AssetType.IMAGE,
            path=path,
            metadata={"prompt": prompt, "reference": str(reference.path)},
        )

    def _make_placeholder(self, prompt: str) -> Path:
        # Minimal valid PNG (1x1 pixel, grey)
        png_header = (
            b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01'
            b'\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00'
            b'\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00'
            b'\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82'
        )
        img_dir = self._output_dir / "assets" / "keyframes"
        img_dir.mkdir(parents=True, exist_ok=True)

        import hashlib
        name = hashlib.md5(prompt.encode()).hexdigest()[:10]
        path = img_dir / f"mock_{name}.png"
        path.write_bytes(png_header)
        return path
