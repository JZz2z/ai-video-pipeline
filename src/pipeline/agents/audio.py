"""Audio agent — TTS narration for each scene."""

from __future__ import annotations

from pipeline.agents.base import BaseAgent
from pipeline.core.models import Project
from pipeline.providers.base import TTSProvider


class AudioAgent(BaseAgent):
    name = "audio"

    def __init__(self, tts: TTSProvider, **kwargs) -> None:
        super().__init__(**kwargs)
        self.tts = tts

    async def run(self, project: Project, **kwargs) -> dict:
        results = []
        for scene in project.scenes:
            if not scene.narration:
                continue
            asset = await self.tts.synthesize(text=scene.narration)
            scene.audio = asset
            results.append({"scene_index": scene.index, "audio": str(asset.path)})

        await self.emit("audio_generated", {"count": len(results)})
        return {"audio_assets": results}
