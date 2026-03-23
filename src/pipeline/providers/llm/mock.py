"""Mock LLM provider for testing pipeline flow without API keys."""

from __future__ import annotations

import json


class MockLLMProvider:
    """Returns plausible structured output for pipeline testing."""

    async def generate(
        self,
        prompt: str,
        system_prompt: str = "",
        temperature: float = 0.7,
        max_tokens: int = 4096,
    ) -> str:
        # Detect what kind of output is expected and return appropriate mock
        prompt_lower = prompt.lower()

        system_lower = system_prompt.lower()

        if "分镜" in prompt_lower or "storyboard" in system_lower or "导演" in system_lower:
            return self._mock_storyboard()
        if "审核" in prompt_lower or "review" in system_lower or "一致性" in system_lower:
            return self._mock_review()
        if "script" in system_lower or "脚本" in prompt_lower or "文案" in system_lower:
            return self._mock_script()
        if "storyboard" in prompt_lower or "分镜" in prompt_lower:
            return self._mock_storyboard()
        return "Mock LLM response for: " + prompt[:100]

    def _mock_script(self) -> str:
        return (
            "为��么猫总是能安全着陆？\n\n"
            "你有没有想过，猫从高处摔下来，为什么总能安然无恙？\n"
            "这背后其实藏着一个精妙的物理学原理——翻正反射。\n\n"
            "当猫感受到自己在下坠的瞬间，内耳的前庭系统会立刻启动。\n"
            "它会先旋转前半身，再旋转后半身，整个过程不到0.3秒。\n\n"
            "但这还不是全部。猫会张开四肢增加空气阻力，\n"
            "就像一个小型降落伞，把终端速度降到约100公里每小时。\n\n"
            "所以下次看到猫从高处跳下，别担心——\n"
            "它早就算好了每一步。"
        )

    def _mock_review(self) -> str:
        return json.dumps({
            "score": 0.85,
            "feedback": "整体叙事流畅，开头hook有效。建议第三段增加具体数据支撑。",
            "suggestions": [
                "增加翻正反射的具体角度数据",
                "结尾可以更有记忆点",
            ],
        }, ensure_ascii=False)

    def _mock_storyboard(self) -> str:
        return json.dumps({
            "scenes": [
                {
                    "index": 0,
                    "description": "开场：猫从高处坠落的慢动作",
                    "narration": "你有没有想过，猫从高处摔下来，为什么总能安然无恙？",
                    "visual_prompt": "slow motion cat falling from height, dramatic lighting",
                    "duration_ms": 5000,
                },
                {
                    "index": 1,
                    "description": "内耳前庭系统特写示意",
                    "narration": "当猫感受到自己在下坠的瞬间，内耳的前庭系统会立刻启动。",
                    "visual_prompt": "anatomical cross-section of cat inner ear, scientific illustration",
                    "duration_ms": 6000,
                },
                {
                    "index": 2,
                    "description": "猫翻转身体的分解动作",
                    "narration": "它会先旋转前半身，再旋转后半身，整个过程不到0.3秒。",
                    "visual_prompt": "cat mid-air rotation sequence, high speed photography style",
                    "duration_ms": 5000,
                },
                {
                    "index": 3,
                    "description": "猫张开四肢像降落伞",
                    "narration": "猫会张开四肢增加空气阻力，就像一个小型降落伞。",
                    "visual_prompt": "cat with limbs spread like parachute, aerial view",
                    "duration_ms": 5000,
                },
                {
                    "index": 4,
                    "description": "猫安全着陆",
                    "narration": "所以下次看到猫从高处跳下，别担心——它早就算好了每一步。",
                    "visual_prompt": "cat landing gracefully on feet, ground level shot",
                    "duration_ms": 4000,
                },
            ]
        }, ensure_ascii=False)
