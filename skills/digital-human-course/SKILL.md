---
name: digital-human-course
description: Turns a 1-page business or training handout into a multilingual (ZH/EN/JA/KO) AI digital human animated video lesson with an offline interactive quiz player. Uses a gated 5-stage 25-step workflow (wf.py + workflow.json) with single-source script compilation, 9-second avatar audition, dry-run cost gates, continuous-audio lip-sync, HyperFrames animation, and 12-item QA verification. Use when the user wants to create a digital human video course, localize a course into multiple languages, build an interactive quiz video player, or run the reusable course production pipeline.
---

# Digital Human Interactive Course Workflow（数字人多语种互动视频课技能）

本技能指导任意 AI Agent（Antigravity / Claude Code / Codex / Cursor / DeepSeek）把一份纯文字或文档讲义，按 **5 阶段 25 步带安全阀的标准化流水线**，端到端制作为带 AI 数字人讲师、动态图解、双语字幕与双击即开离线弹题播放器的多语种视频课。

## 核心工作流一览

```text
S1 内容与大纲    env 自检 → 资料解析● → 立项定位● → 大纲● → 品牌版式●
S2 讲稿与题库    data/script_src.py 唯一源头 → build_data 讲稿表●
S3 声音与形象    音色试听★● → 数字人 9 秒试镜小样★● → 出图前配图清单●
S4 成片          配音★ → 配图★ → 整段连续音频对口型★ → 绿幕抠像 → 统一时间轴 → 动画混音 → 渲染压缩 → 12项质检●
S5 交付与多语种  离线互动播放器 → 译文与发音小抄● → 多语种配音★ → 多语种口型★ → 多语种渲染● → 双语字幕与烧录 → 归档●
```
> 图例：`●` = 必须停下交由用户确认（`wf.py approve`）；`★` = 涉及外部按量服务，必须先不带 `--go` 演练估量并获用户批准后才允许 `--go`。

## 必须遵守的 6 条防翻车铁律

1. **讲稿唯一源头**：所有台词、题目、配图任务、字幕均由 `data/script_src.py` 经 `tools/build_data.py` 派生。改内容只改 `data/script_src.py` 再重跑下游，不手改中间文件。
2. **钱包安全阀（代码级强制拦截）**：一律通过 `python wf.py` 推进步骤。涉及 `paid: true` 步骤时先演练并汇报“段数 · 秒数 · 预计用量”，未拿到用户明确同意并记录 `wf.py approve` 前，绝不传 `--go`。
3. **先试 9 秒、先定一课再批量**：数字人形象与声音必须先用开场第一句做 9 秒并排对比网页由用户拍板；样板课 `qa` 未获人工确认前，不得对后续课时执行扣费步骤。
4. **整段连续音频一次对口型**：讲师口型必须拼接整课连续音频在绿幕底一次性生成，再抠像裁出“开场/结尾半身”与“讲解右上角小圆窗”，彻底杜绝逐句拼接产生的剪口跳帧。
5. **多语种对齐句首、绝不硬提速**：外语配音严格对齐中文定稿句首，动画与弹题节点纹丝不动；译文超长时列出超长句由人机协作精简，不强行拉高倍速；小语种对外前须经母语者校对。
6. **自动质检全过 ≠ 没问题**：听写对稿、逐帧防跳帧/防冻结、互动点自动测试全绿后，最后一关必须由负责人完整看听一遍；成片须显式标明 AI 数字人及 AI 生成标识。

## 标准推进命令（通过 `wf.py`）

```bash
# 1. 初始化新课程项目
python wf.py init --project <课程项目绝对路径>

# 2. 查看全流程步骤与当前卡点
python wf.py list
python wf.py status --project <课程项目绝对路径> --unit 1

# 3. 演练免费/付费步骤（绝不直接带 --go）
python wf.py run <step_id> --project <课程项目绝对路径> --unit 1

# 4. 拿到用户明确口头/书面同意后记录确认并正式执行
python wf.py approve <step_id> --project <课程项目绝对路径> --unit 1 --by <用户称呼> --note "<用户原话>"
python wf.py run <step_id> --project <课程项目绝对路径> --unit 1 --go
```

## 渐进式参考资料

- 面向零代码用户的 **7 步人话对话模板**：见 [references/plain-language-7steps.md](references/plain-language-7steps.md)
- 交付前的 **12 项质量门禁清单**：见 [references/qa-12-gates.md](references/qa-12-gates.md)
- 完整 25 步输入输出、确认点与能力槽位替换指南：见仓库根目录 `AGENTS.md`、`workflow.json`、`providers.json` 与 `docs/`。
