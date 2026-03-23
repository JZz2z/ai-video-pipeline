"""End-to-end smoke test — runs full pipeline with mock providers, no human gates."""

import asyncio
import shutil
from pathlib import Path

import pytest

from pipeline.pipeline import Pipeline


@pytest.fixture
def clean_output():
    output = Path("./output")
    yield output
    if output.exists():
        shutil.rmtree(output)


@pytest.mark.asyncio
async def test_full_pipeline_mock(clean_output):
    """Run the full pipeline with mocks and gates disabled."""
    config = {
        "project": {"output_dir": str(clean_output)},
        "style": {"preset": "cinematic"},
        "pipeline": {
            "human_gates": {
                "script": False,
                "storyboard": False,
                "visual": False,
                "audio": False,
                "compose": False,
            },
            "copy_polish": {"max_rounds": 2, "quality_threshold": 0.8},
            "scene_parallel": {"max_workers": 2},
        },
        "providers": {"llm": "mock", "image": "mock", "video": "mock", "tts": "mock"},
    }

    pipe = Pipeline(config=config)
    project = await pipe.run("为什么猫总是能安全着陆")

    # Verify project state
    assert project.script != ""
    assert len(project.scenes) > 0
    assert project.project_dir().exists()

    # Verify checkpoint exists
    state_file = project.project_dir() / "state.json"
    assert state_file.exists()

    # Verify scenes have clips
    for scene in project.scenes:
        assert scene.clip is not None


@pytest.mark.asyncio
async def test_resume_pipeline(clean_output):
    """Run pipeline, then resume — should skip completed stages."""
    config = {
        "project": {"output_dir": str(clean_output)},
        "pipeline": {
            "human_gates": {k: False for k in ("script", "storyboard", "visual", "audio", "compose")},
            "copy_polish": {"max_rounds": 1, "quality_threshold": 0.5},
        },
    }

    pipe = Pipeline(config=config)
    project = await pipe.run("测试选题")
    project_id = project.id

    # Resume should not fail
    project2 = await pipe.resume(project_id)
    assert project2.id == project_id
    assert project2.script != ""
