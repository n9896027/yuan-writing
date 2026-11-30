# Yuan-Writing

[English](README.en.md) · [安装](#安装) · [快速验证](#验证与回归测试) · [安全与隐私边界](SECURITY.md) · [完整技能入口](skills/yuan-writing/SKILL.md)

面向 Claude Code、Codex、Cursor、Antigravity 与开放 Agent Skills 生态的**中英双语去 AI 味、保真改稿与结构精修技能**。

多数去 AI 味规则只做禁用词替换，容易在润色时顺手改掉数字、代码标识符、限定词强度，或把正常中文思辨对比与学术被动句一刀切删坏。`yuan-writing` 将**规则约束**与**零依赖 Python 3 标准库工具**结合：改前定位结构与句法病灶，改中严守语域和事实边界，改后用确定性脚本核对数字、代码、引用标号与证据标签是否零漂移。

## 核心能力与非目标

### 已实现能力（v1.0.0）

- **六道硬门**：凭据零触碰（Fail-Closed 阻断）+ 稿件防提示注入、事实与证据等级不跨级、语域与真思辨保护、三层去味（架构去闭合 → 推进去连环 → 句法去欧化）、实证免改白名单、最小必要修改。
- **中英双语与简繁双轨**：自动跟随简体（`“”`）或繁体（`「」` 与台湾在地化术语）规范；英文融合常见 AI Slop 清理与 STE80 简明技术英语原则；支持英译中结构脱壳。
- **四种自适应模式**：
  - **直出改稿（默认）**：直接交付可发布正文，不附自评分或过程套话；
  - **只审不改（`audit`）**：输出病灶定位与可执行改法，不改原文；
  - **可撤销修订稿（`revise`）**：先锁 `不动保护项`，逐条标注 `【等义】【推断】【删空】【存疑】`，支持按编号逐字回退；
  - **流水线内嵌（`embedded`）**：供多 Agent 工作流静默调用。
- **本地确定性双脚本（纯 Python 3 标准库，离线零联网）**：
  - [`prose_scan.py`](skills/yuan-writing/scripts/prose_scan.py)：拦截疑似密钥/私钥，剥离代码块与表格后统计 A/B/F/X 分级指标与行号；
  - [`prose_diff.py`](skills/yuan-writing/scripts/prose_diff.py)：比对改写前后数字/量纲、行内代码、代码块、引用标号 `[N]` 与证据标签，支持导出 Markdown `<del>/<ins>` 或离线双栏 HTML 审阅稿。

### 明确非目标（Non-Goals）

- **不是 AI 作者身份鉴定器**：命中某类句式只表示存在可优化的模板化表达，不证明文本由 AI 生成。
- **不承诺绕过外部检测器**：目标是服务人类读者的阅读体验与信息准确度，不针对商业或学术检测黑盒做对抗承诺。
- **不代作者编造经历或数据**：删掉空话后若缺事实支撑，仅输出 `〔需作者补充：…〕` 占位或保持原有概括度。

## 真实改写与保真验证示例

**改前草稿（`prose_scan.py` 检出 A 级 6 处、B 级 8 处、段首 4 连环）：**

> 在当今人工智能飞速发展的时代背景下，本地优先编辑器受到了广泛关注。对于研发团队来说，这次 v2.5.0-dev.5 的升级不仅仅是一次常规修复，更是一场全链路体验的质的跃迁。核心原因只有一个：我们对草稿缓存层进行了全面重构，赋能弱网场景实现降本增效闭环。此外，保存失败时的交互状态也完成了对异常回执的拦截。与此同时，【可验证证据】在 `local-runtime` 实测中，`saveDraft()` 的 p95 延迟从 480ms 降到了 160ms（样本量 1,200 次）[12]。更重要的是，用户输入的备注在断网时不会丢失。从这个角度来看，这标志着协作编辑的新纪元。总而言之，让我们拭目以待，希望这对你有帮助！

**改后成稿（A/B 级命中归零，`prose_diff.py --strict` 校验硬核指标 100% 保留）：**

> 本地优先编辑器的 `v2.5.0-dev.5` 版本重构了草稿缓存层，用于改善弱网环境下的保存稳定性。
>
> 保存失败时，界面会直接拦截迟到的异常回执，用户刚输入的备注仍留在当前编辑框内，断网也不会丢失。【可验证证据】在 `local-runtime` 实测中，`saveDraft()` 的 p95 延迟从 480ms 降到 160ms（样本量 1,200 次）[12]。

## 安装

### 通用安装（Skills CLI：Claude Code / Codex / Cursor / Antigravity 等）

```bash
npx skills add n9896027/yuan-writing -g
```

### Claude Code 插件安装

```text
/plugin marketplace add n9896027/yuan-writing
/plugin install yuan-writing@yuan-writing
```

### Codex 安装

可使用 `$skill-installer` 安装本仓库中的 `skills/yuan-writing`，或手动复制：

```bash
git clone https://github.com/n9896027/yuan-writing.git
cp -R yuan-writing/skills/yuan-writing "${CODEX_HOME:-$HOME/.codex}/skills/"
```

## 使用方式

在任意已挂载宿主中直接按自然语言或技能名调用：

- **日常去套话**：`用 yuan-writing 去掉这段文字的 AI 味，保留所有数字、条件和代码标识符：……`
- **去营销夸饰（需显式授权）**：`用 yuan-writing 改平实点，别吹，保留可核查指标：……`
- **重度黑话长文审阅**：`用 yuan-writing 修订稿模式检查 docs/post.md，先列改动清单（标明等义/推断/删空），等我确认后再写入。`
- **命令行离线扫描与保真门禁**：
  ```bash
  python3 skills/yuan-writing/scripts/prose_scan.py draft.md
  python3 skills/yuan-writing/scripts/prose_diff.py before.md after.md --strict --html review.html
  ```

## 数据访问与隐私说明

- 纯本地源码包（Source-only）：仅包含 Markdown 规则与零外部依赖的 Python 3 标准库脚本。
- **零网络请求、零遥测、零模型下载**：脚本仅读写命令行显式传入的本地文件或标准输入，不发起任何网络连接。
- 遇到疑似密钥或私钥时，`prose_scan.py` 以退出码 `2` 中止且绝不在终端或 JSON 中回显匹配到的敏感字串。详见 [SECURITY.md](SECURITY.md)。

## 验证与回归测试

需要 Python 3.9+（仅使用标准库）：

```bash
# 1. 仓库结构、链接、清单一致性与隐私边界检查
python3 -W error scripts/check_repository.py

# 2. 技能自检与 26 项双向回归基准（10 SF + 10 SNF 零误报 + 2 凭据阻断 + 4 保真拦截）
python3 -W error skills/yuan-writing/evals/run_self_test.py
```

## 方法致谢与许可

本项目的规则体系与评测思路全部独立编写，设计过程中吸收并参考了以下公开研究与开源探索的公开方法论（非代码派生，互不代表官方背书）：

- Wikipedia [Signs of AI writing](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing) 与 [`blader/humanizer`](https://github.com/blader/humanizer) 的模式分级视角；
- [`MrGeDiao/shuorenhua`](https://github.com/MrGeDiao/shuorenhua) 的双向 SF/SNF 测试思路与可撤销修订交互理念；
- StoryScope（[arXiv:2604.03136](https://arxiv.org/abs/2604.03136)）与 [`Nanako0129/sepia`](https://github.com/Nanako0129/sepia) 关于叙事架构层闭合特征的研究讨论；
- ASD-STE100 简明技术英语规范与中文标点用法国家标准（GB/T 15834）。

遵循 [MIT License](LICENSE) 开源。
