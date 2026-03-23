"""Copywriter agent — generates and refines video scripts."""

from __future__ import annotations

from pipeline.agents.base import BaseAgent
from pipeline.core.models import Project
from pipeline.providers.base import LLMProvider


SYSTEM_PROMPT = """你是一个专业的视频文案撰写者。
根据给定的选题，写出一篇适合短视频/中视频的脚本。

要求：
- 开头���有强力hook，3秒内抓住观众
- 叙事节奏紧凑，信息密度高
- 语言口语化、生动、有画面感
- 结尾要有记忆点或行动号召
- 不要用markdown格式，直接输出纯文本脚本
- 用换行分段，每段对应一个分镜"""


REVISE_PROMPT_TEMPLATE = """这是你上一版的脚本：

{draft}

审核反馈如下：
{feedback}

请根据反馈修改脚本，输出完整修改后的版本。"""


class CopywriterAgent(BaseAgent):
    name = "copywriter"

    def __init__(self, llm: LLMProvider, **kwargs) -> None:
        super().__init__(**kwargs)
        self.llm = llm

    async def run(self, project: Project, **kwargs) -> dict:
        feedback = kwargs.get("feedback", "")
        previous_draft = kwargs.get("previous_draft", "")

        if feedback and previous_draft:
            prompt = REVISE_PROMPT_TEMPLATE.format(draft=previous_draft, feedback=feedback)
        else:
            prompt = f"选题：{project.topic}\n\n请为这个选题写一篇视频脚本。"

        script = await self.llm.generate(prompt=prompt, system_prompt=SYSTEM_PROMPT)
        await self.emit("script_drafted", {"script": script})
        return {"script": script}
