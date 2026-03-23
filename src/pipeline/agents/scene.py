"""Scene agent — handles one storyboard scene: keyframes → img2vid."""

from __future__ import annotations

from pipeline.agents.base import BaseAgent
from pipeline.core.models import (
    Asset,
    Frame,
    FrameRole,
    Project,
    Scene as SceneModel,
    SceneStatus,
)
from pipeline.providers.base import ImageProvider, VideoProvider


class SceneAgent(BaseAgent):
    name = "scene"

    def __init__(
        self,
        image: ImageProvider,
        video: VideoProvider,
        **kwargs,
    ) -> None:
        super().__init__(**kwargs)
        self.image = image
        self.video = video

    async def generate_keyframes(
        self,
        scene: SceneModel,
        project: Project,
        prev_tail: Frame | None = None,
    ) -> list[Frame]:
        """Generate head and tail keyframes for a scene.

        If prev_tail is provided, use it as img2img reference for the head frame
        to ensure visual continuity at the cut point.
        """
        style = project.style
        frames: list[Frame] = []

        # -- HEAD frame: constrained by previous scene's tail --
        if prev_tail and prev_tail.asset:
            head_asset = await self.image.img2img(
                prompt=f"transition from previous scene, {scene.visual_prompt}",
                reference=prev_tail.asset,
                style=style,
                strength=0.6,  # keep visual similarity to prev tail
            )
        else:
            head_asset = await self.image.text2img(
                prompt=scene.visual_prompt,
                style=style,
            )

        frames.append(Frame(
            role=FrameRole.HEAD,
            prompt=scene.visual_prompt,
            asset=head_asset,
        ))

        # -- TAIL frame: sets up transition to next scene --
        tail_asset = await self.image.text2img(
            prompt=f"end of scene, {scene.visual_prompt}",
            style=style,
        )
        frames.append(Frame(
            role=FrameRole.TAIL,
            prompt=scene.visual_prompt,
            asset=tail_asset,
        ))

        return frames

    async def generate_video(self, scene: SceneModel, project: Project) -> Asset:
        """Generate video clip from the scene's head keyframe."""
        head = scene.frame_head
        if not head or not head.asset:
            raise ValueError(f"Scene {scene.index} has no head keyframe")

        clip = await self.video.img2vid(
            image=head.asset,
            prompt=scene.visual_prompt,
            duration_ms=scene.duration_ms,
            style=project.style,
        )
        return clip

    async def run(self, project: Project, **kwargs) -> dict:
        scene_index: int = kwargs["scene_index"]
        scene = project.scenes[scene_index]

        # Get previous scene's tail frame for continuity
        prev_tail = None
        if scene_index > 0:
            prev_scene = project.scenes[scene_index - 1]
            prev_tail = prev_scene.frame_tail

        # Step 1: Generate keyframes
        frames = await self.generate_keyframes(scene, project, prev_tail)
        scene.frames = frames
        scene.status = SceneStatus.KEYFRAMES_GENERATED

        await self.emit("scene_keyframes_ready", {
            "scene_index": scene_index,
            "head": str(frames[0].asset.path) if frames[0].asset else None,
            "tail": str(frames[1].asset.path) if frames[1].asset else None,
        })

        # Step 2: Generate video from keyframes
        clip = await self.generate_video(scene, project)
        scene.clip = clip
        scene.status = SceneStatus.VIDEO_GENERATED

        await self.emit("scene_video_ready", {
            "scene_index": scene_index,
            "clip": str(clip.path),
        })

        return {"scene_index": scene_index, "clip": str(clip.path)}
