<!--
SDD Plan 模板
Spec 通过评审（reviewed）之后才写这个文件。
重点写「影响面」和「为什么不用别的方案」——半年后你会感谢自己。
-->

# M3-02 RAG 评测集 — 技术方案

## 1. 方案概述

改三处、加两个文件：`assistant/app/rag.py` 加「命中词元数」相关性闸门并给每条 `Hit` 打 `strong/weak`；`tools.py` 把 `confidence`+`note` 透给模型、`agent.py` 的 SYSTEM_PROMPT 与产物块相应处理；新增 `scripts/eval/questions.jsonl`（30 题）与 `scripts/eval_rag.py`（检索层评测）。

核心做法：**不按绝对分数过滤，只按「命中了几个不同查询词元」打置信标记，不丢召回**。原因是实测分数不可比（库外题 3.9 > 合法题 2.13），而词元数在本题集上能把两类完全分开（gold ≥2、库外 ≤1）。

## 2. 影响面

| 层 | 文件/对象 | 改动类型 |
|---|---|---|
| 数据库 | `kb_doc` / `kb_chunk` | 只读，无变更 |
| 后端实体 | — | 无（Java 侧不动） |
| 后端 Service | — | 无 |
| 后端接口 | — | 无新增端点 |
| 前端页面 | — | 不改（`citation_list` 新增字段前端可忽略；本轮不重建 `dist/`） |
| 权限菜单 | — | 无 |
| 定时/异步 | — | 无 |
| 助理 · 检索 | `assistant/app/rag.py` | 新增 `query_terms()` / `_matched_terms()` / `confidence_of()`；`Hit` 加 2 字段；`search()` 计算置信度 |
| 助理 · 配置 | `assistant/app/config.py` | 新增 `RAG_MIN_MATCH_TERMS`（默认 2，可环境变量覆盖） |
| 助理 · 工具 | `assistant/app/tools.py` | `search_docs` 返回体加 `confidence` / `note` |
| 助理 · Agent | `assistant/app/agent.py` | SYSTEM_PROMPT 第 8 条；`citation_list` 带 `confidence`/`matchedTerms`；weak 时前置提示块 |
| 助理 · LLM | `assistant/app/llm.py` | mock 分支按 `confidence` 拒答，不再引用撞词条款 |
| 评测 | `scripts/eval/questions.jsonl` | 新增（30 题） |
| 评测 | `scripts/eval_rag.py` | 新增（检索层评测 + 门槛判定） |
| 测试 | `scripts/assistant_sse_test.py` | 改：双场景断言 + 失败返回 exit 1（原为只打印） |

## 3. 关键设计决策

### 决策 1：闸门用「命中词元数」，不用绝对分数阈值

- **选择**：查询切 2-gram（去虚词），统计命中块里出现了几个不同词元；`< RAG_MIN_MATCH_TERMS`（2）判 weak。
- **理由**：实测库外题 top1 分数 3.9 **高于**合法题最低 2.13，绝对阈值必然误杀；而覆盖率也切不开（A2 与 F2 同为 0.20）。词元数在 23 道题上零重叠。
- **否掉的方案**：
  1. 固定分数阈值（如 `< 2.0` 丢弃）——实测直接误杀 B1（2.13）、C4（2.74）、B2（3.67）。
  2. 查询词覆盖率阈值——A2（合法）与 F2（库外）同为 0.20，无法分开。
  3. 引入 embedding 做语义过滤——台账 §4 已砍独立向量库，且本轮无 embedding 来源。
- **代价**：阈值 2 在小语料（16 块）上拟合，换语料后可能偏；所以做成环境变量，且**只标记不丢弃**，最坏是多一次提示。

### 决策 2：weak 不丢结果，交给模型拒答

- **选择**：`search()` 仍返回全部 hits，只打 `confidence=weak`；工具侧补 `note`，提示词第 8 条要求「weak 时只能答没有相关规定」。
- **理由**：硬过滤会把 B2（gold 命中但词元 0，因原文「A、B、C 三级」含顿号）这种真结果删掉，召回从 100% 掉到 94.4%；而不丢结果 + 明确提示，既不损召回，也能阻止编答案。
- **否掉的方案**：直接过滤 weak hits——召回先掉，且用户看不到「其实检索到了什么」。
- **代价**：依赖模型遵守提示词；mock 模式若不管 confidence 就会出现假依据，所以同轮修 `llm.py` 的 mock 分支（AC-11）。

### 决策 3：本轮只测检索层，端到端归 P0-6

- **选择**：评测脚本只跑 `rag.search()`，E 类 7 题显式 SKIP 并打印原因。
- **理由**：无 `DEEPSEEK_API_KEY` 时 mock 是固定链路（永远先调 `search_docs`），工具选择准确率恒为假；硬跑会产出无意义数字。
- **否掉的方案**：mock 下也报「端到端准确率」——会把固定链路当模型能力，属虚标。
- **代价**：30 题里 7 题暂时无数字；Key 到位后在同一题库上补 `--llm` 阶段即可。

### 决策 4：`precision@5` 不作为门槛

- **选择**：报告 `precision@5` 但门槛只用 `hit@1` 与库外误召回。
- **理由**：每题 gold 多为 1 条，top5 全返回时 precision 上限就是 1/5=20%，25.6% 不代表「引用不准」。
- **代价**：需要在报告里写明口径，否则易被误读。

## 4. 实施步骤

1. 只读实测：语料规模、`rag.py` 无门槛、跑 5 道库外题确认误召回。
2. 建 `scripts/eval/questions.jsonl` 30 题（gold 按 `kb_chunk` 实际 id 标注）。
3. 建 `scripts/eval_rag.py`，先跑出**未加闸门**的基线：hit@1 88.9%、库外误召回 4/5。
4. 实测三种候选判据（分数 / 覆盖率 / 词元数），确认只有词元数可分。
5. 改 `rag.py` / `config.py` / `tools.py` / `agent.py`，复跑：库外 strong 误召回 4 → 0。
6. 修 `llm.py` mock 分支，使库外问题不再编依据。
7. 改 `assistant_sse_test.py` 为双场景 + 真退出码，验证块结构。
8. 回归：smoke / sse / draft / guard / workbench（51 项）+ 13 组 ERP。
9. 文档：SDD 三件套、台账 §12、PROGRESS、ROADMAP、README、基线报告。

## 5. 测试策略

| AC | 验证方式 | 覆盖点 |
|---|---|---|
| AC-1 | `scripts/eval_rag.py` schema 校验 | 30 题、id 唯一、kind 合法、字段齐全 |
| AC-2 | `last_run.json` 的 docCount/toolCount/oobCount | 类别分布 18/7/5 |
| AC-3 | 脚本汇总输出 | hit@1、recall@5、MRR |
| AC-4 | `oobFalseHit` | 库外 strong 误召回 = 0 |
| AC-5 | 对照加闸门前记录 | recall@5 不变（100%）、B2 仍命中 |
| AC-6 | `--verbose` + smoke 工具直连 | confidence/note 字段 |
| AC-7 | `assistant_sse_test.py` 场景 2 | 提示块位置、citation_list.confidence |
| AC-8 | `docStrongRate` | 误标弱相关 ≤ 1/18 |
| AC-9 | workbench `--with-regression` | 51/51、13 组零 FAIL |
| AC-10 | `sdd_check --all` / `py_compile` / 断链扫描 | 文档与代码一致性 |
| AC-11 | sse 场景 2 的 reply 文本 | mock 不编依据；脚本真返码 |

**回归范围**：`search_docs` 返回体变化会影响 `/chat`、`/chat/stream`、`/debug/tool` 三条链路 → 跑 smoke（工具直连）、sse（流式块）、draft（草稿）、guard（设防 38 项）、workbench（51 项）；ERP 13 组与助理无关但按约定一起跑。

## 6. 风险

| 风险 | 触发条件 | 应对 |
|---|---|---|
| 阈值过拟合小语料 | 语料扩到 50 篇 | 阈值环境变量化；M4-1 后必须重跑并重新定阈 |
| 模型忽略 weak 提示 | 真实 Key 下仍引用撞词条款 | 提示词 + note 双保险；P0-6 用真实 Key 复测同一题库 |
| 前端不认新字段 | 旧 `dist/` 渲染 `citation_list` | 只增字段不改结构，旧前端忽略即可；本轮不重建 dist |
| 评测数字被当成端到端结论 | 论文口径 | 脚本与报告首段写明「只测检索层」，E 类显式 SKIP |

## 7. 工作量估算

| 项 | 预估 | 说明 |
|---|---|---|
| 后端 | 0 | Java 侧零改动 |
| 前端 | 0 | 不改页面、不重建 dist |
| 数据 | 0 | 只读知识库 |
| 助理 | 4 文件（rag/config/tools/agent/llm） | 闸门 + 透传 + 提示词 + mock |
| 测试 | 1 新脚本 + 1 改造 | `eval_rag.py`、`assistant_sse_test.py` |
| 文档 | SDD 三件套 + 基线报告 + 5 处台账 | — |
