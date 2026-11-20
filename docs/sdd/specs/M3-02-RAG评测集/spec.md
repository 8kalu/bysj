<!--
SDD Spec 模板
填写要求：
1. 每个一级标题都要有内容，没有就写「无」，不要删标题
2. FR 编号连续（FR-1、FR-2…），每条只描述一件事
3. AC 必须写成「可被第三方判定真假」的句子，并在同一行标注验证方式
4. 数据变更没想清楚之前，不要进入 reviewed 状态
-->

# M3-02 RAG 评测集 — 规格说明

## 0. 元信息

| 项 | 值 |
|---|---|
| 编号 | M3-02 |
| 状态 | done |
| 所属阶段 | M3（ROADMAP M3-4 评测集 / 台账 P1-1 第一段） |
| 关联路线图项 | M3-4「RAG 评测集 30 问 → 命中率 / 引用准确率基线数字」 |
| 关联表 | 只读 `kb_doc` / `kb_chunk`，不新增表 |
| 关联接口 | `POST /chat`、`POST /chat/stream`（工具返回体增字段）；无新增端点 |
| 创建日期 | 2026-11-11 |

> 开工前实测（2026-11-11，非凭记忆）：
> - 语料规模：`kb_doc` **3 篇**（采购管理制度 / 供应商管理办法 / 年度采购框架合同）、`kb_chunk` **16 块**，无评测集、无 `scripts/eval/`。
> - `assistant/app/rag.py` 只有 `MysqlNgramRetriever`，**没有任何相关性门槛**，`search_docs` 原样返回 top-k。
> - 首次跑题即暴露真问题：5 道库外问题里 **4 道返回了条款**，且无关题 top1 分数（3.9）**高于合法题最低分**（2.13）——绝对分数不可比。
> - 覆盖率指标也切不开：A2（合法）与 F2（库外）同为 0.20，B2（合法）与 F4（库外）同为 0.00。
> - **命中词元数**可切开：18 道文档题的 gold 命中词元 ≥2（唯一例外 B2=0，因原文写作「A、B、C 三级」含顿号），5 道库外题最高仅 1。
> - 本轮不配 `DEEPSEEK_API_KEY`（用户稍后提供），故只测检索层，端到端留给 P0-6。

## 1. 背景与问题

课题题目是「基于 RAG 与大语言模型」，M3-4 的验收是「评测集能跑出第一版数字」，但此前：

1. 没有任何评测集，无法回答「检索准不准」「引用靠不靠谱」，论文里只能写形容词。
2. 更严重的是检索层**不设门槛**：ngram 是字面匹配，一个 2-gram 撞词就拿到非零分（「人民法院」撞「人民币汇率」、「补货流程」撞「注册流程」、「申请准入」撞「CE 认证怎么申请」）。模型把这些条款当依据，就会在「公司制度没规定的事」上编出答案——这比召回率低更危险。
3. 用绝对分数做门槛行不通：实测库外题 3.9 分高于合法题 2.13 分，任何单点阈值都会同时误杀真问题或放过假问题。

## 2. 目标

1. 落一份 **30 题**评测集，覆盖制度检索、合同条款、跨文档对比、业务数据、知识库外五类，每题带可判定的 gold 标注。
2. 落一个**可重复执行**的评测脚本，输出命中率 / 召回 / 引用准确率 / 库外误召回的第一版数字，并落盘逐题明细。
3. 用实测数据定出**相关性闸门**，让「字面撞词」不再被当成依据，同时**不牺牲召回**。

## 3. 非目标

- 不做端到端（LLM 规划 / 要点覆盖）评测：需 `DEEPSEEK_API_KEY`，归 P0-6。
- 不扩充语料（3→50 篇归 M4-1）、不做混合检索 / embedding / RRF（M4-2）、不做三组对照实验（M4-4）。
- 不做术语同义词、不做分词服务、不上向量库（台账 §4 已砍独立向量库）。
- 不改前端、不重建 `dist/`（结论只影响后端返回体与提示词；前端渲染保持兼容）。
- 不写开题报告（用户要求功能落地后再写）。

## 4. 场景与用户故事

- 作为论文作者，我要一条命令跑出「30 题命中率多少」，**以便**在开题/初稿里写数字而不是形容词。
- 作为论文作者，我要看到每道题命中第几名、命中了哪个条款块，**以便**定位是语料问题还是检索问题。
- 作为业务员，我问「商标注册流程」时，助理应回答「制度里没有相关规定」，**而不是**拿《采购管理制度》第一条来凑。
- 作为业务员，我问「供应商 A/B/C 级待遇」时，即使条款里写的是「A、B、C 三级」，也不该因为排版差异被判成「查不到」而丢失召回。
- 异常流程：数据库连不上时，评测脚本必须报错退出，不得输出 0 分假装跑通。

## 5. 功能需求（FR）

| 编号 | 需求 | 优先级 |
|---|---|---|
| FR-1 | 新增 `scripts/eval/questions.jsonl`：30 题，每题含 `id/category/kind/question`；`kind=doc` 带 `gold_chunks`+`min_gold`+`answer_points`；`kind=tool` 带 `expect_tools`；`kind=oob` 不带 gold | P0 |
| FR-2 | 新增 `scripts/eval_rag.py`：读题库 → 校验 schema（缺字段/重复 id/kind 非法/库外题带 gold 均报错）→ 逐题检索 → 打印表格 + 汇总 | P0 |
| FR-3 | 指标口径：`hit@1`、`hit@3`、`recall@k`、`MRR`、`precision@k`、库外误召回数；库外「误召回」定义为**返回了被判为 strong 的条款** | P0 |
| FR-4 | 结果落盘 `scripts/eval/last_run.json`，含聚合指标与逐题 top 明细（chunkId / score / matchedTerms / confidence） | P0 |
| FR-5 | `rag.py` 增加相关性闸门：查询按 2-gram 切词元（与 `ngram_token_size=2` 对齐、去虚词），命中不同词元数 < `RAG_MIN_MATCH_TERMS`（默认 2）→ `confidence=weak`；**不丢弃 hits** | P0 |
| FR-6 | `Hit` 增加 `matched_terms` / `confidence` 字段；新增 `confidence_of(hits)` 汇总为 `strong/weak/none` | P0 |
| FR-7 | `tools.search_docs` 返回体增加 `confidence` 与 `note`：`none` 提示「没有检索到，请回答查不到」，`weak` 提示「只是字面撞词，不是依据」 | P0 |
| FR-8 | `agent.SYSTEM_PROMPT` 增加第 8 条：`confidence=weak` 或带 note 时不得把条款当依据，只能答「没有相关规定」 | P0 |
| FR-9 | `agent._to_blocks` 的 `citation_list` 带 `confidence` 与每项 `matchedTerms`；weak/none 时先补一条「低置信度检索」提示块 | P1 |
| FR-10 | 评测脚本设收口门槛：文档类 `hit@1 ≥ 70%` 且库外 strong 误召回 `= 0`，否则 `exit 1` | P0 |
| FR-11 | 既有助理脚本（smoke / sse / draft / guard / workbench）与 13 组 ERP 回归保持全绿 | P0 |

## 6. 数据变更

无。只读 `kb_doc` / `kb_chunk`。

| 表 | 变更 | 字段 | 类型 | 可空 | 默认值 | 说明 |
|---|---|---|---|---|---|---|
| 无 | 无 | 无 | 无 | 无 | 无 | 不新增表/列；评测集以 JSONL 形式入库到仓库 |

**兼容性**：`search_docs` 返回体只**新增**字段（`confidence` / `note` / 每项 `matchedTerms`），既有调用方与前端渲染不受影响；`rag.search()` 的 `Hit` 新增字段带默认值，`to_dict()` 向后兼容。

## 7. 接口变更

| 方法 | 路径 | 权限点 | 入参 | 出参 | 说明 |
|---|---|---|---|---|---|
| POST | `/chat`、`/chat/stream` | `require_user` | 不变 | 工具块 `citation_list` 新增 `confidence`，items 新增 `matchedTerms`；weak 时多一条「低置信度检索」text 块 | 无新增端点 |
| — | `tools.search_docs` | 内部工具 | `query` / `top_k` | 新增 `confidence: strong/weak/none`、`note`（none/weak 时） | 模型据此拒答 |
| — | CLI `scripts/eval_rag.py` | 本地 | `--questions` / `--top-k` / `--json` / `--sweep` / `--verbose` | 表格 + JSON + 退出码 | 新增脚本 |

## 8. 权限与数据范围

- 评测脚本直连数据库只读 `kb_chunk`（与本机 `assistant/app/db.py` 同一连接配置），不经过 HTTP、不需要 token。
- 闸门是检索内部逻辑，不涉及权限；`/chat` 的身份校验仍由 `auth.require_user`（M2-06）负责，本轮不改。
- `search_docs` 的 `note` 只包含固定文案，不泄露表名、SQL 或其它用户数据。

## 9. 验收标准（AC）

- **AC-1** 题库恰为 30 题，`id` 不重复，`kind` 只含 doc/tool/oob，字段完整性校验 0 报错｜验证：`python scripts/eval_rag.py`（schema 校验失败即 exit 1）
- **AC-2** 类别分布为 制度 6 / 供应商管理 4 / 框架合同 5 / 跨文档对比 3 / 业务数据 7 / 知识库外 5｜验证：`last_run.json` 的 `aggregate.docCount=18 / toolCount=7 / oobCount=5`
- **AC-3** 文档类 `hit@1 ≥ 70%`、`recall@5 = 100%`（实测 hit@1 88.9%、MRR 0.935）｜验证：`scripts/eval_rag.py` 汇总输出
- **AC-4** 5 道库外题中，被判为 strong 的误召回 **0 道**（实测 0/5；改前 4/5 会返回条款被当依据）｜验证：`scripts/eval_rag.py` 的 `oobFalseHit`
- **AC-5** 加闸门后 hits **不被硬过滤**：文档类 `recall@5` 与加闸门前一致（均 100%），B2 仍命中 gold 只是标 weak｜验证：对照 `last_run.json` 与改前手工记录
- **AC-6** `search_docs` 对库外问题返回 `confidence=weak` 且带 `note`；对正常问题返回 `confidence=strong` 且无 note｜验证：`scripts/eval_rag.py --verbose` + `assistant_smoke_test.py` 工具直连段
- **AC-7** `citation_list` 块含 `confidence`，items 含 `matchedTerms`；weak 时块列表首项为「低置信度检索」text 块｜验证：`scripts/assistant_sse_test.py` 事件序列 + 块内容检查
- **AC-8** 闸门误标合法题为 weak 的比例 ≤ 1/18（实测 1/18，B2 因「A、B、C 三级」顿号排版）｜验证：`last_run.json` 的 `aggregate.docStrongRate=0.944`
- **AC-9** 既有 4 个助理脚本全绿、`assistant_workbench_test.py --with-regression` 51/51 全 OK、13 组 ERP 回归零 FAIL｜验证：脚本 exit 0
- **AC-10** `sdd_check.py --all` 全 PASS、`py_compile` OK、文档断链 0｜验证：最终自检命令
- **AC-11** mock 模式也遵守闸门：库外问题不再输出「根据《…》第…条」，改为「制度与合同里没有相关规定」；且 `assistant_sse_test.py` 由「只打印」改为**失败返回 exit 1**（原先假绿）｜验证：`scripts/assistant_sse_test.py` 场景 2 的 reply 文本

## 10. 风险与回滚

| 风险 | 影响 | 应对 |
|---|---|---|
| 语料仅 16 块，题目偏原文用词 | 命中率数字偏乐观，不能当最终结论 | 报告写明「16 块小语料 + 5 题库外」的适用范围；M4-1 扩语料后必须重跑 |
| 闸门阈值 2 在小语料上拟合 | 换语料后可能误杀 | 阈值走环境变量 `RAG_MIN_MATCH_TERMS`，且**只打 weak 不丢结果**，最坏情况是多一次提示、少一次编答 |
| weak 标记被模型忽略 | 仍可能引用撞词条款 | SYSTEM_PROMPT 第 8 条 + 工具 note 双保险；端到端效果由 P0-6 真实 Key 验证 |
| 评测脚本被误当「端到端指标」 | 论文口径错误 | 脚本首行与报告均写明「只测检索层」；E 类 7 题显式 SKIP 并打原因 |
| `precision@5` 被误读为 25.6% 很差 | 结论误导 | 报告中说明：每题 gold 多为 1 条而 top5 全返回，precision 天然偏低；引用准确率以 hit@1 计 |

**回滚方案**：删 `scripts/eval/` + `scripts/eval_rag.py` 即回到无评测状态；闸门回滚只需把 `RAG_MIN_MATCH_TERMS` 设为 0（所有 hit 恒 strong），代码不用改。

## 11. 开放问题

无。D1（只测检索层，端到端归 P0-6）、D2（闸门用命中词元数而非绝对分数，且只标记不过滤）、D3（不扩语料、不做混合检索）均基于本轮实测数据定案，理由见 §0 实测段。
