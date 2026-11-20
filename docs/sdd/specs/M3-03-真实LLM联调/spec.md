# M3-03 真实LLM联调 — 规格说明

## 0. 元信息

| 项 | 值 |
|---|---|
| 编号 | M3-03 |
| 状态 | draft |
| 所属阶段 | M3 |
| 关联路线图项 | M3-1（功能闭环）、P0-6 |
| 关联表 | `ai_audit_log`（token / 延迟 / 工具链落审计） |
| 关联接口 | `POST /chat/stream`、`GET /health` |
| 创建日期 | 2026-11-11 |

## 1. 背景与问题

`assistant/app/llm.py` 早已实现 DeepSeek（OpenAI 兼容）接入，`config.llm_enabled()` 以
`DEEPSEEK_API_KEY` 是否为空决定真实调用还是 mock。但 Key 一直未配置，导致：

1. **所有历史验收（冒烟 / SSE / 工作台 51 项）实际跑的是 mock 分支**。mock 的固定链路是
   `search_docs`，因此「模型会不会选对工具」这条最关键的链路**从未被真实验证过**——
   7 道业务数据题（E1~E7）需要 `query_purchase_orders` / `get_supplier_profile` / `query_stock` /
   `get_kpi` / `create_po_draft` 等工具，mock 一律不调，测试必然「通过」但无意义。
2. `scripts/eval_rag.py` 只覆盖**检索层**（hit@1 / recall / 库外误召回），不覆盖规划与工具调用。
3. 没有端到端断言脚本，也没有 token / 延迟基线，无法回答「接真模型后贵不贵、慢不慢」。

## 2. 目标

1. 注入 `DEEPSEEK_API_KEY`（仅环境变量）后，E 类 7 题**工具选择全部正确**、工具无报错、回答非空且不含「模拟模式」话术。
2. 产出第一版真实基线：每题延迟、输入/输出 token、端到端总耗时，写进文档供后续对照。
3. 把「用 mock 跑出假分数」变成**跑不出来的错**：评测脚本在 `llm=mock` 时直接拒绝运行并返回非 0。

## 3. 非目标

1. 不引入 embedding / 向量库 / 混合检索——那是 M4-1~M4-4，本轮只测现有 ngram 检索 + 真模型。
2. 不做前端改动、不重建 `dist/`。
3. 不改业务后端（`erp` 的 Java 侧）任何代码。
4. 不做多轮长会话、不做 30 题全量端到端（文档类 18 题已由 `eval_rag.py` 覆盖检索层）。
5. 不把 Key 写入任何被 Git 跟踪的文件。

## 4. 场景与用户故事

- 作为买方采购员，我希望问「现在还有几张采购单没审核」时助理直接查库给数字，以便不用自己翻列表。
- 作为采购员，我希望问「供应商 3000001 的账期是多少天」时助理读供应商档案，而不是拿制度条款糊弄我。
- 作为开发者，我希望配置 Key 后**一条命令**就能判定整条链路是否真的通，以便不再靠肉眼看日志。
- 异常流程：Key 无效/欠费时，接口应返回可读错误（`error` 事件或 HTTP 4xx/5xx），而不是静默降级成 mock 或返回空回答。

## 5. 功能需求（FR）

| 编号 | 需求 | 优先级 |
|---|---|---|
| FR-1 | `GET /health` 的 `llm` 字段准确反映当前是否为真实模型（`deepseek` / `mock（未配置…）`） | P0 |
| FR-2 | 配置 Key 后 `/chat/stream` 走真实 DeepSeek，`done.trace.mock=false`，并回传 `promptTokens/completionTokens/latencyMs` | P0 |
| FR-3 | 新增 `scripts/eval_e2e.py`：逐题跑 E 类 7 题，硬断言工具覆盖、工具状态、回答非空、无 mock 话术 | P0 |
| FR-4 | 评测脚本在服务端 `llm=mock` 时拒绝运行并返回退出码 1（可用 `--allow-mock` 显式绕过，仅自测脚本用） | P0 |
| FR-5 | 评测结果落 `scripts/eval/last_e2e.json`，含逐题工具链、token、延迟，供文档引用 | P1 |
| FR-6 | 补 `assistant/requirements.txt` 与 `assistant/.env.example`（P2-3），使换机器可装可跑 | P1 |

## 6. 数据变更

无。审计仍写既有 `ai_audit_log`（`token_in` / `token_out` / `latency_ms` / `tool_trace` 字段已存在）。

**兼容性**：无回填。

## 7. 接口变更

无新增接口。仅复用：

| 方法 | 路径 | 权限点 | 入参 | 出参 | 说明 |
|---|---|---|---|---|---|
| GET | `/health` | 无（本机自用） | — | `llm` / `db` / `erp` / `draftStore` | 联调前用它判断是否配了 Key |
| POST | `/chat/stream` | HS256 token 验签 + ERP 活跃校验 | `sessionId` / `question` / `token` | SSE：`meta/step_*/block/done/error` | `done.trace` 带 mock 标记与 token 用量 |

## 8. 权限与数据范围

沿用 M2-06：`token` 验签后再查 ERP 活跃状态；工具查数走 ERP 接口而非直连库，故数据权限与登录用户一致。
本轮不改权限逻辑，评测统一用 `admin` 账号（与历史回归一致）。

## 9. 验收标准（AC）

- **AC-1** `/health` 在未配 Key 时返回含「mock」的 `llm`；配置后返回以 `deepseek` 开头｜验证：`curl /health` 前后各一次
- **AC-2** E 类 7 题工具选择全部命中 `expect_tools`，通过率 100%｜验证：`scripts/eval_e2e.py`（退出码 0）
- **AC-3** 7 题中每题的 `done.trace.mock` 均为 `false`｜验证：`scripts/eval_e2e.py` 内置硬断言 + `last_e2e.json`
- **AC-4** 任一题不得出现工具 `status=error`，回答长度 ≥ 8 且不含「模拟模式」｜验证：同上
- **AC-5** 服务端 `llm=mock` 时 `eval_e2e.py` 返回退出码 1 并打印拒绝原因｜验证：不配 Key 直接运行（实测 EXIT=1）
- **AC-6** 产出 token / 延迟基线写进 `docs/`，含逐题数值｜验证：`scripts/eval/last_e2e.json` 与文档数字一致
- **AC-7** 引入 Key 不改变既有行为：`assistant_workbench_test.py --with-regression` 仍 51/51 OK｜验证：回归脚本
- **AC-8** Key 不出现在任何被跟踪文件中｜验证：`git diff --cached | grep sk-` 为空 + `.gitignore` 已忽略 `.env`
- **AC-9** `assistant/requirements.txt` 与 `assistant/.env.example` 存在，且变量名与 `config.py` 逐一对应｜验证：人工逐条核对 + `run.ps1` 用相对 libs 路径可启动
- **AC-10** `sdd_check.py --all` 全 PASS、`py_compile` OK、文档断链 0｜验证：自检命令

## 10. 风险与回滚

| 风险 | 影响 | 应对 |
|---|---|---|
| Key 欠费 / 限流（429） | 联调中断，评测中途失败 | `LLM_TIMEOUT=60` 已设；评测按题独立，失败题不影响其他题；日志保留原始错误 |
| 模型选错工具（如该 `create_po_draft` 却去 `search_docs`） | E 类题不通过 | 正是本轮要暴露的问题；记入基线，通过提示词第 1~6 条针对性修，不硬编码分支 |
| Key 泄漏进 Git / 日志 | 资损 + 安全事故 | 只走环境变量；`.gitignore` 忽略 `.env*` 但保留 `.env.example`；审计不落 Key |
| 模型回复慢导致验收超时 | 误判失败 | 单题超时 180s；延迟写入基线供后续判断 |
| 评测污染业务数据（E7 建草稿） | 草稿残留 | 草稿只进 Redis `erp-ai:draft:*`，TTL 900s 自动过期，**不落库、不生成正式采购单** |

**回滚方案**：代码侧无破坏性改动（新增脚本 + 可选 dotenv 加载）。不配 Key 即回退到 mock，行为与联调前一致；
`config.py` 的 dotenv 加载写在外层 `try/except` 中，缺包/坏文件均静默跳过。

## 11. 开放问题

1. 真实联调后若工具选择有错，是改提示词还是加 few-shot 示例？——先按提示词改，避免把答案写死。
2. 语料扩到 50 篇后 `RAG_MIN_MATCH_TERMS=2` 需重新标定（已在 M3-02 记录）。
3. 成本单价（T0b）是否按 DeepSeek 官方价写入文档？需确认口径后单独做。
4. 是否需要把 `eval_e2e.py` 纳入发版门槛？——目前需要 Key，暂作为手动门槛，不进 CI。
