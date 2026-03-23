# AI Video Pipeline — Design Spec

## Overview

An AI-powered video production pipeline where humans only provide topic selection.
Everything else — copywriting, storyboarding, visual generation, audio, composition —
is handled by specialized AI agents coordinated by a Director agent.

## Core Requirements

1. **Human decides topics only** — all production is AI-driven
2. **Human-in-the-loop gates** — program pauses at key checkpoints for y/n approval
3. **Checkpoint/resume** — pipeline state persists to disk, can resume from any stage
4. **Style consistency** — global style spec + reference image + keyframe anchoring
5. **Frame head/tail splicing** — adjacent scenes share boundary frames for smooth transitions
6. **Multi-agent parallel** — each scene gets its own agent for maximum throughput
7. **Adversarial copy polish** — writer vs reviewer iterate until quality threshold met
8. **Content-adaptive length** — video duration determined by content volume, not preset

## Architecture

### Layer Diagram

```
┌──────────────────────────────────────────────────────────┐
│                     CLI / Runner                          │
├──────────────────────────────────────────────────────────┤
│                  Pipeline (stages)                        │
│  Script → Storyboard → Visual → Audio → Compose          │
├──────────────────────────────────────────────────────────┤
│                    Agents                                 │
│  Director │ Copywriter │ Reviewer │ Scene │ Audio │ Comp  │
├──────────────────────────────────────────────────────────┤
│                 Human Gate                                │
│  Terminal preview (image/text) + y/n input                │
├──────────────────────────────────────────────────────────┤
│              Provider Abstraction                         │
│  LLM │ Image │ Video │ TTS │ BGM                         │
├──────────────────────────────────────────────────────────┤
│                Core Primitives                            │
│  Project │ Scene │ Frame │ Style │ Asset │ Checkpoint     │
└──────────────────────────────────────────────────────────┘
```

### Pipeline Flow

```
Topic (human input)
  │
  ▼
[Script Stage] ─── Copywriter ⇄ Reviewer (adversarial, max N rounds)
  │                    ▼
  │              [HUMAN GATE: review script]
  ▼
[Storyboard Stage] ─── Director decomposes into scenes
  │                     Director defines StyleSpec + generates Scene 1 keyframe (style anchor)
  │                          ▼
  │                    [HUMAN GATE: review storyboard + style anchor]
  ▼
[Visual Stage] ─── N Scene Agents in parallel
  │                 Each: generate keyframes (head+tail constrained) → img2vid
  │                 Director reviews cross-scene consistency
  │                          ▼
  │                    [HUMAN GATE: review all scene clips]
  ▼
[Audio Stage] ─── TTS narration + BGM selection + SFX
  │                          ▼
  │                    [HUMAN GATE: review audio]
  ▼
[Compose Stage] ─── FFmpeg: stitch clips + audio + subtitles + transitions
  │                          ▼
  │                    [HUMAN GATE: review final video]
  ▼
Output: final.mp4
```

### Human Gate Design

At each gate, the pipeline:
1. Saves current state to checkpoint
2. Displays preview in terminal (text for scripts, image paths for keyframes, plays audio)
3. Waits for user input: `y` (approve) / `n` (reject with feedback) / `s` (skip gate)
4. On reject: passes feedback to the responsible agent for revision, re-enters gate
5. On approve: proceeds to next stage

### Checkpoint/Resume Design

```
output/<project_id>/
├── state.json              # { current_stage, current_step, created_at, resumed_at }
├── checkpoints/
│   ├── script.json         # Script stage output
│   ├── storyboard.json     # Storyboard + style spec
│   ├── visual/
│   │   ├── scene_001.json  # Per-scene checkpoint
│   │   └── scene_002.json
│   ├── audio.json
│   └── compose.json
└── assets/
    ├── keyframes/
    ├── clips/
    ├── audio/
    └── final/
```

Resume logic:
- `pipeline resume <project_id>` reads state.json
- Skips completed stages (loads from checkpoint)
- Resumes from the incomplete stage/scene

### Style Consistency System

1. **StyleSpec** — YAML/dict defining: color palette, art style, aspect ratio, mood, typography
2. **Style anchor** — First scene's keyframe, approved by human, becomes the reference image
3. **Per-scene injection** — Every scene agent receives StyleSpec + style anchor as img2img reference
4. **Director review** — After all keyframes generated, Director agent compares them for drift

### Frame Head/Tail Splicing

Each scene produces:
- `frame_head`: first keyframe of the scene
- `frame_tail`: last keyframe of the scene
- Scene N's `frame_head` is generated with Scene N-1's `frame_tail` as conditioning input
- This creates visual continuity at cut points
- Director reviews all tail→head pairs before approving

### Adversarial Copy Polish

```
round = 0
while round < max_rounds:
    draft = copywriter.write(topic, feedback=reviewer_feedback)
    score, feedback = reviewer.review(draft)
    if score >= threshold:
        break
    round += 1
```

Reviewer evaluates: narrative flow, hook strength, pacing, clarity, emotional arc.
Both agents share the same StyleSpec for tone consistency.

### Provider Abstraction

All AI services behind Protocol interfaces:

- `LLMProvider`: generate text (script, reviews, scene descriptions)
- `ImageProvider`: text2img, img2img with style reference
- `VideoProvider`: img2vid, vid2vid
- `TTSProvider`: text to speech
- `BGMProvider`: background music selection/generation

Swap providers via config without touching agent code.

## Tech Stack

- Python 3.12+
- asyncio for concurrency
- pydantic for data models
- PyYAML for config
- FFmpeg (subprocess) for video composition
- Rich for terminal UI (previews, progress)

## Config Example

```yaml
project:
  output_dir: ./output

style:
  preset: cinematic    # loads from config/styles/cinematic.yaml

pipeline:
  human_gates:
    script: true
    storyboard: true
    visual: true
    audio: false       # skip audio review
    compose: true

  copy_polish:
    max_rounds: 5
    quality_threshold: 0.8

providers:
  llm: claude
  image: flux
  video: kling
  tts: edge
```
