<div align="center">

<img src="assets/logo.svg" alt="Digital Human Course Skills Logo" width="84" height="84" /> &nbsp;&nbsp; <img src="assets/ruomushuzhou-logo.png" alt="若木书舟 ruomushuzhou Logo" width="84" height="84" />

# Digital Human Course Skills · 数字人多语种互动视频课工作流

**把一页文字讲义变成「AI 数字人 + 动画图解 + 自动弹题播放器」的中 / 英 / 日 / 韩四语视频课 · 通用多智能体工作流与技能库（v1.0）**

<sub>出品与开源维护：**若木书舟（Ruomu Shuzhou / `ruomushuzhou`）**</sub>

**简体中文** · [English](docs/i18n/README.en.md)

[![Online 4-Language Demo](https://img.shields.io/badge/🎬_在线四语互动体验厅-免下载试看与弹题-e2b862?style=for-the-badge)](https://morningwishing.github.io/digital-human-course-skills/)
[![GitHub Release](https://img.shields.io/badge/📦_完整成片与离线播放器-v1.0.0_(ZH/EN/JA/KO)-239662?style=for-the-badge)](https://github.com/morningwishing/digital-human-course-skills/releases/tag/v1.0.0)
[![Studio](https://img.shields.io/badge/若木书舟-ruomushuzhou-14362b?style=for-the-badge)](https://github.com/morningwishing/digital-human-course-skills)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg?style=for-the-badge)](LICENSE)

</div>

> 面向 **Antigravity / Claude Code / Codex / Cursor / 独立 Python CLI** 的开源数字人互动视频课生产线。
> 由真实案例《外贸新人入门》第 6 课《报价与贸易术语（EXW / FOB / CIF）》中、英、日、韩四语定稿过程提炼而来——**不绑定单一 Agent、不绑定单一云厂商**：内置 **唯一讲稿源头编译、9 秒试镜比稿、代码级花钱演练闸门（`wf.py`）、整段连续音频一次对口型、HyperFrames 动画合成、离线双语自动弹题播放器** 与 **12 项交付质检**。

> *声明：示例视频与配图中的讲师均为 AI 数字人，配音与画面均由 AI 生成或合成。*

---

## 🎬 免下载在线体验与完整成片

<div align="center">

<a href="https://morningwishing.github.io/digital-human-course-skills/" title="点击进入在线四语数字人互动课体验厅">
  <img src="docs/assets/00_cover_5x2_banner.jpg" alt="一页外贸讲义丢给 Agent 做出四语数字人互动课" width="820" />
</a>

*▲ 点击上方封面进入 **[在线四语互动体验厅](https://morningwishing.github.io/digital-human-course-skills/)** ：直接播放 35 秒四语无缝接力实片、切换中/英/日/韩预览，并亲手体验视频播到关键处**自动暂停弹出双语单选题**的交互效果！*

</div>

- **在线互动体验厅（GitHub Pages）**：https://morningwishing.github.io/digital-human-course-skills/
- **第 6 课中/英/日/韩 1080p 完整成片（3m05s）与双击即开离线播放器**：见 [GitHub Release v1.0.0](https://github.com/morningwishing/digital-human-course-skills/releases/tag/v1.0.0)

---

## 🧭 7 步人话路线图 vs 5 阶段 25 步带闸门流水线

无论你是**零代码创作者**（照着 [7 步人话指令手册](skills/digital-human-course/references/plain-language-7steps.md) 跟 Agent 对话），还是**工程/平台团队**（直接调 `wf.py` + `workflow.json` 接入自有工作台），背后跑的是同一条严密防翻车的流水线：

![开工准备与7步人话路线图](docs/assets/01_agent_prep_and_7step_roadmap.jpg)

```mermaid
flowchart LR
    S1["S1 内容与大纲<br/>env 自检 → 资料解析● → 定位● → 大纲● → 版式●"] --> S2["S2 唯一总底稿<br/>script_src.py → build_data 讲稿表●"]
    S2 --> S3["S3 声音与形象<br/>音色试听★● → 9秒试镜小样★● → 配图清单●"]
    S3 --> S4["S4 成片与质检<br/>配音★ → 配图★ → 整段对口型★ → 抠像 → 统一时间轴 → 动画混音 → 渲染 → 12项质检●"]
    S4 --> S5["S5 互动与四语交付<br/>离线弹题播放器 → 译文读法● → 多语配音★ → 多语口型★ → 双语字幕 → 归档●"]
```
<sub>图例：<code>●</code> 必须停下交由负责人确认（<code>wf.py approve</code>） ｜ <code>★</code> 按量计费步骤，默认只演练报用量，未确认直接由代码拦下</sub>

### 核心防踩坑机制（已固化进代码与 Skill）
1. **讲稿唯一源头（Single Source of Truth）**：所有配音任务、数字人任务、配图清单、双语字幕和随堂题全部由 `data/script_src.py` 编译派生。改台词只改源头，杜绝半路打补丁错位。
2. **代码级钱包安全阀（`wf.py`）**：按量步骤默认仅演练汇报“段数 · 秒数 · 预计用量”；未获 `wf.py approve` 时执行 `--go` 直接返回退出码 `2` 拦截；样板课未通过 `qa` 人工确认前，后续课时禁止扣费。
3. **9 秒试镜 + 整段连续音频一次对口型**：先挑 3–5 位形象各跑 9 秒对比页定人设；正式成片拼接整课连续音频在绿幕底一次性生成口型，彻底杜绝逐句拼接的剪口跳帧。
4. **一套时间轴裂变多语种**：外语配音严格对齐中文定稿句首；译文超长就精简句子，绝不硬拉高倍速；字母缩写（如 `EXW`、`FOB`）通过读法小抄单独校正发音，画面原字保持不变。
5. **12 项自动化 + 人工终审质检**：听写对稿、逐帧扫描跳帧与小窗冻结、自动化播放器测试全绿后，最后一关仍由人戴耳机完整看听拍板。

---

## 📦 仓库包含内容

| 模块 | 路径 | 说明 |
| :--- | :--- | :--- |
| **多智能体技能与规则** | `AGENTS.md` · `CLAUDE.md` · `plugin.json`<br/>`.claude-plugin/` · `.cursor/rules/` · `skills/digital-human-course/` | 兼容 Antigravity / Claude Code / Codex / Cursor；内含 [SKILL.md](skills/digital-human-course/SKILL.md)、[7 步人话指令手册](skills/digital-human-course/references/plain-language-7steps.md) 与 [12 项质检清单](skills/digital-human-course/references/qa-12-gates.md) |
| **状态机与安全阀引擎** | `wf.py` · `workflow.json` · `providers.json` | 零第三方依赖运行器（强制花钱演练闸门、确认点记录与样板课锁）+ 7 大可替换能力槽位清单（含本地开源替代方案） |
| **模型无关提示词与范例** | `prompts/` · `templates/` | 6 份起草提示词 + 中性版式 `brand.example.json` + 《外贸新人入门》第 6 课 Incoterms 2020 完整讲稿范例 |
| **核心生产与质检工具** | `tools/` · `animated/` · `subs/` | 讲稿编译、精确时间轴、配音/生图/数字人适配、绿幕抠像与小圆窗裁切、HyperFrames 动画与原创合成配乐、双语字幕烧录、跳帧与听写质检 |
| **离线四语互动播放器** | `player/` | 双击 `index.html` 离线打开，播到练习点自动停住弹双语题、实战对话盲听隐藏字幕、支持四语界面切换、零外网 CDN |
| **字体引导与离线自检** | `scripts/bootstrap_assets.py`<br/>`scripts/smoke_test_pipeline.py` · `tests/` | 一键拉取 SIL-OFL 开源字体；免 API Key 离线全链路冒烟测试与 140+ 项 `pytest` 自动化测试 |
| **工程文档与在线体验厅** | `docs/` | 完整 25 步确认点文档、能力槽位与成本优化文档、平台集成约定及 GitHub Pages 体验厅 |

---

## 🤖 多智能体平台安装方式

```bash
# 方式 1：通用 Agent Skills CLI (skills.sh)
npx skills add morningwishing/digital-human-course-skills

# 方式 2：Codex / Claude Code 插件市场
codex plugin marketplace add https://github.com/morningwishing/digital-human-course-skills.git --ref main
codex plugin add digital-human-course@digital-human-course-skills

# 方式 3：Antigravity / Cursor / 任意 Agent 直接克隆
git clone https://github.com/morningwishing/digital-human-course-skills.git
```

> 作为 Antigravity 插件使用时，根目录已完整配置 `plugin.json`、`assets/logo.svg`、`skills/digital-human-course/SKILL.md` 与 `AGENTS.md`。不熟悉命令行的新手，也可以直接把本仓库链接发给你的 Agent 工具，并复制 [7 步人话指令手册](skills/digital-human-course/references/plain-language-7steps.md) 一步步推进。

---

## 🚀 3 步快速上手（含免密钥离线验证）

### 第 1 步：安装 Python 依赖并准备开源字体

```bash
pip install -r requirements.txt
# 自动下载 SIL-OFL 开源中英字体（加 --all-cjk 一并下载日/韩字体）
python scripts/bootstrap_assets.py --download-fonts
```

### 第 2 步：运行免 API Key 离线冒烟测试与单元测试

无需填写任何外部平台密钥，先验证闸门拦截、唯一源头讲稿编译与离线播放器测试全部通过：

```bash
python scripts/smoke_test_pipeline.py
python -m pytest tests -q
```

### 第 3 步：初始化你的第一门新课

```bash
python wf.py init --project /path/to/my-first-course
# 将 .env.example 复制为 /path/to/my-first-course/.env.local 并填入你选用的服务密钥
python wf.py run env --project /path/to/my-first-course
python wf.py status --project /path/to/my-first-course --unit 1
```

接下来只需让你的 Agent 遵循 `AGENTS.md` 按 `wf.py status` 推进：遇到 `●` 停下来审看拍板，遇到 `★` 先演练报用量，确认后再执行 `--go`。

---

## 🔍 核心流程视觉拆解

| 讲义变五段式唯一总底稿 | 5 位候选数字人 9 秒试镜对比 |
| :---: | :---: |
| ![讲义变底稿](docs/assets/02_handout_to_5part_script.jpg) | ![9秒试镜](docs/assets/03_avatar_9s_audition_compare.jpg) |

| 离线自动弹题播放器与三道质检 | 四语对齐句首与双语字幕实拍 |
| :---: | :---: |
| ![播放器与质检](docs/assets/05_interactive_player_and_3gate_qa.jpg) | ![四语对齐](docs/assets/06_multilingual_4langs_alignment.jpg) |

---

## 📄 开源许可与致谢

- 源码与工作流文档采用 **MIT License** 开源（见 [LICENSE](LICENSE)）。
- 随仓附带的 19 个转场音效来自 Pixabay 免版税商用授权（详见 [assets/sfx/CREDITS.md](assets/sfx/CREDITS.md)）；字体遵循 SIL Open Font License 1.1（详见 `assets/fonts/` 下各 `LICENSE-*.txt`）。
- 姐妹开源项目：**[City Arc Film Skills · 《一眼故乡 · 20秒33镜》](https://github.com/morningwishing/city-arc-film-skills)**（若木书舟 `ruomushuzhou`）。
