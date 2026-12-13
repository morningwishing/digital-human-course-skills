<div align="center">

<img src="../../assets/logo.svg" alt="Digital Human Course Skills Logo" width="84" height="84" /> &nbsp;&nbsp; <img src="../../assets/ruomushuzhou-logo.png" alt="Ruomu Shuzhou Logo" width="84" height="84" />

# Digital Human Course Skills

**Turn a 1-Page Handout into a 4-Language (ZH / EN / JA / KO) AI Digital Human Animated & Interactive Quiz Video Course — Agent-Neutral Reusable Workflow & Multi-Agent Skill Library (v1.0)**

<sub>Created &amp; maintained by **Ruomu Shuzhou (`ruomushuzhou`)**</sub>

[简体中文](../../README.md) · **English**

[![Online 4-Language Demo](https://img.shields.io/badge/🎬_Online_4--Language_Showcase-Play_%26_Quiz_Demo-e2b862?style=for-the-badge)](https://morningwishing.github.io/digital-human-course-skills/)
[![GitHub Release](https://img.shields.io/badge/📦_1080p_Masters_%26_Offline_Player-v1.0.0-239662?style=for-the-badge)](https://github.com/morningwishing/digital-human-course-skills/releases/tag/v1.0.0)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg?style=for-the-badge)](../../LICENSE)

</div>

> An agent-neutral, open-source video course production pipeline compatible with **Antigravity, Claude Code, Codex, Cursor, and standalone Python CLI**.
> Distilled from real production of *Foreign Trade Starter — Lesson 6: Quotes & Trade Terms (EXW / FOB / CIF)* across Chinese, English, Japanese, and Korean. Features **single-source script compilation, 9-second avatar auditioning, code-enforced dry-run cost gates (`wf.py`), single continuous-audio lip-sync (zero jump cuts), HyperFrames animation, an offline interactive quiz player, and 12-item QA checks**.

> *Disclosure: The instructor featured in the sample videos and visuals is an AI digital human; voiceovers and visuals are AI-generated or synthesized.*

---

## Highlights

- **Single Source of Truth (`data/script_src.py`)**: Voiceover jobs, lip-sync segments, storyboard prompts, bilingual subtitles, and interactive quizzes all compile from one script file.
- **Code-Enforced Cost Gates (`wf.py`)**: Every metered API step defaults to dry-run estimation. Running `--go` without an explicit `wf.py approve` record is blocked with exit code `2`. Other lessons cannot spend quota until the pilot lesson passes human `qa` approval.
- **Zero-Jump-Cut Lip-Sync**: Audition 3–5 avatars with 9-second clips first; generate the full lesson from one continuous audio track on green screen and crop cleanly into half-body intro/outro + top-right circular PiP.
- **4-Language Alignment Without Speed-Up**: Every translated line starts at the exact timestamp of its source line so animations and quiz anchors never drift. Long translations are shortened rather than sped up.
- **Offline Interactive Quiz Player (`player/`)**: Double-click `index.html` with zero external CDN requests—pauses automatically at checkpoints for bilingual quizzes, hides subtitles during blind-listening roleplay, and switches UI/subtitles across ZH/EN/JA/KO.

---

## Install for Any AI Agent

```bash
# Option 1: Agent Skills CLI
npx skills add morningwishing/digital-human-course-skills

# Option 2: Codex / Claude Code Plugin Marketplace
codex plugin marketplace add https://github.com/morningwishing/digital-human-course-skills.git --ref main
codex plugin add digital-human-course@digital-human-course-skills

# Option 3: Clone directly for Antigravity / Cursor / CLI
git clone https://github.com/morningwishing/digital-human-course-skills.git
```

## Quickstart (Offline Verification with Zero API Keys)

```bash
pip install -r requirements.txt
python scripts/bootstrap_assets.py --download-fonts
python scripts/smoke_test_pipeline.py
python -m pytest tests -q
```

To initialize your own course workspace:

```bash
python wf.py init --project /path/to/my-course
python wf.py list
python wf.py status --project /path/to/my-course --unit 1
```

See [skills/digital-human-course/SKILL.md](../../skills/digital-human-course/SKILL.md) and [AGENTS.md](../../AGENTS.md) for the complete 5-stage, 25-step agent execution protocol.
