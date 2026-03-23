"""Reviewer agent — evaluates scripts in adversarial loop with copywriter."""

from __future__ import annotations

import json

from pipeline.agents.base import BaseAgent
from pipeline.core.models import Project
from pipeline.providers.base import LLMProvider


SYSTEM_PROMPT = """你是一个严格的视频脚本审核专家。
你的任务是评估脚本质量并给出结构化反馈。

评估维度（每项0-1分）：
1. hook力��� - 开头3秒能否抓住观众
2. 叙事流畅度 - 逻辑是否通顺，节奏是否紧凑
3. 信息密度 - 是否有足够的干货
4. 画面感 - 文案是否容易转化为视觉画面
5. 记忆点 - 结尾是否有留下印象的力量

输出JSON格式：
{
    "score": 0.85,
    "dimensions": {
        "hook": 0.9,
        "narrative": 0.8,
        "density": 0.85,
        "visual": 0.9,
        "memorable": 0.8
    },
    "feedback": "总体评价和改进建议",
    "suggestions": ["具体建议1", "具体建议2"]
}"""


class ReviewerAgent(BaseAgent):
    name = "reviewer"

    def __init__(self, llm: LLMProvider, **kwargs) -> None:
        super().__init__(**kwargs)
        self.llm = llm

    async def run(self, project: Project, **kwargs) -> dict:
        script = kwargs.get("script", project.script)
        prompt = f"请审核以下视频脚本：\n\n{script}"

        response = await self.llm.generate(prompt=prompt, system_prompt=SYSTEM_PROMPT)

        try:
            result = json.loads(response)
        except json.JSONDecodeError:
            result = {"score": 0.7, "feedback": response, "suggestions": []}

        await self.emit("script_reviewed", {"score": result.get("score", 0)})
        return result
