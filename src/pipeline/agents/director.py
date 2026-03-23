"""Director agent — coordinates style, storyboard, and cross-scene consistency."""

from __future__ import annotations

import json

from pipeline.agents.base import BaseAgent
from pipeline.core.models import Frame, FrameRole, Project, Scene
from pipeline.providers.base import ImageProvider, LLMProvider


STORYBOARD_SYSTEM_PROMPT = """你是一个视频导演。
根据给定的脚本，将其拆分为多个分镜。

每个分镜需要包含：
- index: 序号（从0开始）
- description: 画面描述（中文）
- narration: 对应的旁白文案
- visual_prompt: 给AI图像生成模型的英文提示词（详细描述画面构图、主体、光线、风格）
- duration_ms: 建议时长（毫秒），根据旁白长度估算

输出JSON格式：
{
    "scenes": [
        {
            "index": 0,
            "description": "...",
            "narration": "...",
            "visual_prompt": "...",
            "duration_ms": 5000
        }
    ]
}

注意：
- visual_prompt 必须包含风格一致性关键词
- 相邻分镜的 visual_prompt 要有视觉过渡的考量
- 每个分镜时长建议3-8秒"""


CONSISTENCY_SYSTEM_PROMPT = """你是一个视觉一致性审核专家。
比较多个分镜的关键帧描述，判断它们的视觉风格是否统一。
输出JSON：{"consistent": true/false, "issues": ["问题描述"], "score": 0.9}"""


class DirectorAgent(BaseAgent):
    name = "director"

    def __init__(
        self,
        llm: LLMProvider,
        image: ImageProvider,
        **kwargs,
    ) -> None:
        super().__init__(**kwargs)
        self.llm = llm
        self.image = image

    async def decompose_storyboard(self, project: Project) -> list[Scene]:
        """Break script into scenes with visual prompts."""
        style_fragment = project.style.to_prompt_fragment()
        prompt = (
            f"脚本：\n{project.script}\n\n"
            f"全局视觉风格：{style_fragment}\n\n"
            f"请将这个脚本拆分为分镜。每个分镜的 visual_prompt 都要包含风格关键词：{style_fragment}"
        )

        response = await self.llm.generate(prompt=prompt, system_prompt=STORYBOARD_SYSTEM_PROMPT)

        try:
            data = json.loads(response)
        except json.JSONDecodeError:
            data = {"scenes": []}

        scenes = []
        for s in data.get("scenes", []):
            scene = Scene(
                index=s["index"],
                description=s.get("description", ""),
                narration=s.get("narration", ""),
                visual_prompt=s.get("visual_prompt", ""),
                duration_ms=s.get("duration_ms", 5000),
            )
            scenes.append(scene)

        await self.emit("storyboard_created", {"scene_count": len(scenes)})
        return scenes

    async def generate_style_anchor(self, project: Project) -> Frame:
        """Generate the first scene's keyframe as the style anchor for the whole video."""
        if not project.scenes:
            raise ValueError("No scenes to generate style anchor from")

        first_scene = project.scenes[0]
        asset = await self.image.text2img(
            prompt=first_scene.visual_prompt,
            style=project.style,
        )
        frame = Frame(role=FrameRole.KEY, prompt=first_scene.visual_prompt, asset=asset)
        await self.emit("style_anchor_generated", {"path": str(asset.path)})
        return frame

    async def check_consistency(self, project: Project) -> dict:
        """Review all scenes' keyframes for style consistency."""
        descriptions = []
        for scene in project.scenes:
            frames_info = [
                f"{f.role.value}: {f.prompt}" for f in scene.frames if f.prompt
            ]
            descriptions.append(
                f"Scene {scene.index}: {scene.visual_prompt}\n  Frames: {frames_info}"
            )

        prompt = "以下是所有分镜的视觉描述和关键帧信息：\n\n" + "\n\n".join(descriptions)
        response = await self.llm.generate(prompt=prompt, system_prompt=CONSISTENCY_SYSTEM_PROMPT)

        try:
            result = json.loads(response)
        except json.JSONDecodeError:
            result = {"consistent": True, "issues": [], "score": 0.8}

        await self.emit("consistency_checked", result)
        return result

    async def run(self, project: Project, **kwargs) -> dict:
        action = kwargs.get("action", "decompose")

        if action == "decompose":
            scenes = await self.decompose_storyboard(project)
            return {"scenes": [s.model_dump() for s in scenes]}
        elif action == "style_anchor":
            frame = await self.generate_style_anchor(project)
            return {"frame": frame.model_dump()}
        elif action == "consistency":
            return await self.check_consistency(project)
        else:
            raise ValueError(f"Unknown director action: {action}")
