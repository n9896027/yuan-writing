# Yuan-Writing

[English](README.en.md) · [安装](#安装) · [快速验证](#验证与回归测试) · [安全与隐私边界](SECURITY.md) · [完整技能入口](skills/yuan-writing/SKILL.md)

面向 Claude Code、Codex、Cursor、Antigravity 与开放 Agent Skills 生态的**中英双语去 AI 味、保真改稿与结构精修技能**。

润色技术说明、研究报告或产品文案时，先定位套话，再核对原文和改稿中的数字、代码、链接和限制条件。两项检查都能离线运行。

## 主要功能（v1.0.0）

- **编辑与审阅**。默认直接交稿。`audit` 只指出问题和改法。`revise` 提供编号修订，可逐项撤销。`embedded` 在核验通过后仅返回正文。
- **中文和英文**。保留简繁用词、术语、真实对比和合乎语境的被动句。根据体裁判断是否修改。
- [文风扫描器](skills/yuan-writing/scripts/prose_scan.py) 报告自然度、逐行统计、匹配片段、列号和建议。采用 10 分制，保留一位小数。代码块、行内代码与引用区块不参与文风评分。
- [零漂移对账器](skills/yuan-writing/scripts/prose_diff.py) 在每次润色或改稿交付前必跑。按出现顺序和次数核对数字、金额、百分比、日期、范围、版本、代码、命令、参数、路径、URL、引用、证据标签和常见否定词。支持输出 Markdown 或离线 HTML 对照稿。

规则命中只提示值得复核的地方。不能根据分数判定作者身份或承诺绕过检测。没有材料支持的细节留给作者补充。

## 改稿示例

将下面两段分别保存为 `source.md` 和 `revised.md`。

```text
一句话总结：这项更新赋能开发者。`saveDraft()` 的 p95 延迟从 480ms 降到 160ms [12]。
```

```text
`saveDraft()` 的 p95 延迟从 480ms 降到 160ms [12]。
```

原稿命中一句结论提示和一个空泛用词，自然度为 `8.7 / 10`。删去第一句后为 `10.0 / 10`。对账通过。如果把改稿的 `160ms` 换成 `150ms`，对账会列出两处数值及行列号，退出码为 `1`。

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

安装后可直接提出编辑要求。

- **日常去套话**：`用 yuan-writing 去掉这段文字的 AI 味，保留所有数字、条件和代码标识符：……`
- **去营销夸饰（需显式授权）**：`用 yuan-writing 改平实点，别吹，保留可核查指标：……`
- **长文审阅**：`用 yuan-writing 修订稿模式检查 docs/post.md，先列改动清单（标明等义/推断/删空），等我确认后再写入。`

在仓库根目录复现示例。两条扫描命令可加 `--json` 获取完整明细。

```bash
python3 skills/yuan-writing/scripts/prose_scan.py source.md
python3 skills/yuan-writing/scripts/prose_scan.py revised.md
python3 skills/yuan-writing/scripts/prose_diff.py source.md revised.md --html review.html
```

对账默认严格执行，旧命令中的 `--strict` 仍可使用。只有退出码 `0` 允许交稿。退出码 `1` 表示未经批准的变化或篇幅异常，`2` 表示输入或执行失败。已核准的勘误使用 `--allowlist corrections.json` 逐项说明。详见 [评分方法、勘误格式与识别边界](skills/yuan-writing/references/verification.md)。通过后仍须人工复核否定对象、指代和论证关系。

## 数据访问与隐私说明

- 纯本地源码包（Source-only）：仅包含 Markdown 规则与零外部依赖的 Python 3 标准库脚本。
- **零网络请求、零遥测、零模型下载**：脚本仅读写命令行显式传入的本地文件或标准输入，不发起任何网络连接。
- 遇到疑似密钥或私钥时，两项工具都以退出码 `2` 中止且绝不在终端或 JSON 中回显匹配到的敏感字串。详见 [SECURITY.md](SECURITY.md)。

## 验证与回归测试

需要 Python 3.9+（仅使用标准库）：

```bash
python3 -W error -m unittest discover -s tests -v
python3 -W error scripts/check_repository.py

# 可独立运行的 48 个样例（32 个文风扫描、2 个敏感内容阻断、14 个保真核验）
python3 -W error skills/yuan-writing/evals/run_self_test.py
```

## 方法致谢与许可

本项目的规则体系与评测思路全部独立编写，设计过程中吸收并参考了以下公开研究与开源探索的公开方法论（非代码派生，互不代表官方背书）：

- Wikipedia [Signs of AI writing](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing) 与 [`blader/humanizer`](https://github.com/blader/humanizer) 的模式分级视角；
- [`MrGeDiao/shuorenhua`](https://github.com/MrGeDiao/shuorenhua) 的双向 SF/SNF 测试思路与可撤销修订交互理念；
- StoryScope（[arXiv:2604.03136](https://arxiv.org/abs/2604.03136)）与 [`Nanako0129/sepia`](https://github.com/Nanako0129/sepia) 关于叙事架构层闭合特征的研究讨论；
- ASD-STE100 简明技术英语规范与中文标点用法国家标准（GB/T 15834）。

遵循 [MIT License](LICENSE) 开源。
