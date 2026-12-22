# 英文反 AI Slop、简明技术英语与中英双语校准

本文件供 `yuan-writing` 在处理**英文文稿、中英双语 README/论文、或英译中/中译英去翻译腔**时按需加载。

---

## 一、五类常见英文套话（先核对语境）

1. **Staged Contrasts (`Not X, but Y` / `It's not just about X—it's about Y`)**：除非真在纠正明确的事实误解，否则删除铺垫，直接陈述主张。
2. **Throat-Clearing & Chatbot Wrappers**：删除 `Here's the thing:`、`Let's dive in`、`At its core`、`In today's fast-paced landscape`、`Great question!`、`I hope this helps!`、`Let that sink in.`。
3. **Shallow `-ing` Participial Tails（句尾表层分词拔高）**：AI 极爱在陈述事实后挂一条空洞分词尾巴——`...highlighting its commitment to innovation`、`...underscoring the importance of X`、`...showcasing a seamless workflow`。有真实因果时改写为独立子句，纯拔高时直接截断删除。
4. **Inflated Significance & Overused Lexicon**：当下列词汇仅充当场面话而无具体技术指向时，替换为平实动词或具体名词：
   - 动词：`delve`, `leverage`（可用 `use` 时）, `harness`, `foster`, `spearhead`, `underscore`, `unleash`, `unlock`, `elevate`, `streamline`, `navigate`
   - 名词/形容词：`tapestry`, `testament`, `beacon`, `realm`, `paradigm shift`, `pivotal`, `crucial`, `vital`, `groundbreaking`, `seamless`, `robust`（无容错定义时）, `comprehensive`, `meticulous`
   - 系动词回避：把矫揉造作的 `serves as` / `stands as` / `boasts` / `features` 还原为 `is` / `has`。
5. **Mechanical Triads & Em-Dash Chains**。三个形容词并列（`adjective, adjective, and adjective`）时，删去意思重复的修饰词。英文正文每段最多用 1 处 em dash 补充说明，禁止在同一句中嵌套使用两处破折号。

---

## 二、英文技术与工程写作：STE80 简明原则

写英文 README、架构文档、API 说明、Runbook 与提交信息时，借鉴 ASD-STE100 的 80% 实用子集（STE80）：

- **一词一义、主动优先**：操作步骤使用祈使句（`Run the check before deploying.`），故障与行为描述指明真实施事组件（`The server drops expired tokens` 优于 `Expired tokens are dropped`；仅在施事者未知或无关紧要的方法论段落保留被动）。
- **句长克制但不断裂**：程序性操作句控制在 20 词以内，解释性语句控制在 28 词以内，删除 `in order to`（改 `to`）、`due to the fact that`（改 `because`）、`utilize`（改 `use`）。
- **禁止装饰性粗体列表**：若每条 bullet 都是 `**Bold Label:** Restating the bold label in a full sentence`，去掉重复句子或还原为连贯段落。
- **英文引号一致性**：英文技术 Markdown 默认使用直引号 `"` 与 `'`，不混入中文全角标点。

---

## 三、英译中与双语文档对照防坑守则

将英文论文、博客或技术规范译为中文，或同步维护 `README.md` 与 `README.en.md` 时，执行以下结构脱壳：

| 英文原结构 | 生硬直译腔（应避免） | 自然中文母语结构 |
| :--- | :--- | :--- |
| `It is important to note that X fails when Y.` | 值得注意的是，当 Y 发生时 X 会失败。 | Y 发生时，X 会失败。 |
| `X allows users to inspect Y without Z.` | X 允许用户在不进行 Z 的情况下对 Y 进行检查。 | 用户可用 X 直接检查 Y，无需 Z。 |
| `The failure was caused by a race condition in...` | 该故障是由……中的竞态条件所导致的。 | 故障源于……的竞态条件。 |
| `Most signals change with the model and genre.` | 大多数信号随着模型和体裁的变化而变化。 | 多数信号随模型和文体而变。 |
| 名词复数与冠词 `a / one of the` | 这是一个……之一 / 们（如“设备们”） | 省略冗余的“一个”；非人称名词绝不加“们” |

### 双语核对
- 双语版本可采用各自自然的表达，但**事实、数据、版本号、命令参数、限制条件与证据级别（如 `static` / `mock` / `local-runtime`、预印本状态）必须 100% 等价**。
- 不得在英文版写谨慎限定（`may reduce latency under contention`），中文版却译成绝对承诺（`大幅降低延迟`）。
