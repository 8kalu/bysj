# 智能助理服务

> Python FastAPI + DeepSeek。通过 HTTP 调用 RuoYi 的 ERP 接口，**透传用户 token**，不持有超管权限。
> 2026-11-11 M2-06 起，所有带 token 的入口都要过 **HS256 验签 + ERP 活跃校验**。

## 目录

```
assistant/
├── run.ps1              启动脚本（依赖路径按 $PSScriptRoot/libs 解析）
├── requirements.txt     7 个直接依赖，版本按 libs 实装锁定（M3-03）
├── .env.example         25 个环境变量模板，与 config.py 逐条对应（M3-03）
├── libs/                vendored 依赖（cp312，Python 3.12 专用）
└── app/
    ├── config.py        环境变量配置（可选加载 .env）
    ├── auth.py          JWT 验签 + ERP 活跃校验 + 缓存（M2-06）
    ├── draft_store.py   草稿 Redis 存储 + TTL（M3-01）
    ├── db.py            MySQL 访问
    ├── rag.py           检索层（接口 + MySQL ngram 实现）
    ├── tools.py         8 个工具：JSON Schema + 实现
    ├── llm.py           DeepSeek 只读工具参数提取
    ├── agent.py         Agent Loop + 产物块组装
    ├── audit.py         ai_audit_log 落库
    └── main.py          FastAPI 路由
```

> 依赖清单以 `requirements.txt` 为准，`libs/` 是离线 vendored 副本。
> 重装：`python -m pip install --target .\libs -r requirements.txt`。

## 启动

```powershell
cd erp-ai\assistant
# 依赖是 cp312，必须用项目 Python 3.12（run.ps1 里写死了路径）
$env:DEEPSEEK_API_KEY = "sk-..."          # 可选，开启模型辅助查询
$env:ENABLE_DEBUG_TOOLS = "1"             # 仅本地联调需要 /debug/tool，默认关闭
.\run.ps1
```

打开 http://127.0.0.1:8000/docs 可以直接调接口。

**Key 不落盘**：默认只走环境变量（关窗口即失效）。换机器/长期开发可 `copy .env.example .env` 后填写，
`config.py` 会自动加载；`.env` 已在 `.gitignore` 中，且**显式环境变量优先于 `.env`**。

### 环境变量（M2-06 新增）

| 变量 | 默认值 | 说明 |
|---|---|---|
| `ERP_JWT_SECRET` | `abcdefghijklmnopqrstuvwxyz` | **必须与后端 `application.yml` 的 `sa-token.jwt-secret-key` 一致**，换密钥两边同步 |
| `ALLOWED_ORIGINS` | 本机 `localhost/127.0.0.1` + 80/5173/8081 | CORS 白名单，逗号分隔；不再放开 `*` |
| `ENABLE_DEBUG_TOOLS` | `0` | 设 `1` 才开放 `/debug/tool/{name}`，且仍强制验签 |
| `TOKEN_CACHE_TTL` | `30` | ERP 活跃校验结果缓存秒数 |

### 环境变量（M3-01 新增，草稿 Redis）

| 变量 | 默认值 | 说明 |
|---|---|---|
| `REDIS_HOST` / `REDIS_PORT` | `127.0.0.1` / `6379` | 与后端共用同一 Redis |
| `REDIS_PASSWORD` | `ruoyi123` | 对齐 `application-dev.yml`；空字符串表示无密码 |
| `REDIS_DB` | `0` | 键前缀 `erp-ai:draft:` 与 Sa-Token 键空间隔离 |
| `REDIS_TIMEOUT` | `1` | 连接/读超时秒数；不重试，挂了立刻报错 |
| `DRAFT_TTL_SECONDS` | `900` | 草稿有效期（Redis SETEX） |

> 本机 Redis 是 **5.0.14.1**（Windows 移植版），**不支持 `HELLO 3`**：
> `draft_store.py` 显式 `protocol=2`，否则 redis-py 8.x 默认 RESP3 会报 `unknown command HELLO`。

## 接口

| 方法 | 路径 | 鉴权 | 说明 |
|---|---|---|---|
| GET | `/health` | 无 | DB / ERP / LLM / **draftStore** 四项状态 |
| GET | `/tools` | 无 | 工具清单（OpenAI function calling 格式） |
| POST | `/chat` | 验签 + 活跃 | 问题 → 工具链 → 回复 + 产物块，并写审计 |
| POST | `/chat/stream` | 验签 + 活跃 | SSE 版：首帧 `meta{runId,sessionId}`，随后 `step_start`/`step_end`/`block`/`done`；取消时 `cancelled` |
| POST | `/chat/cancel` | 验签 + 活跃 + run 归属 | 取消生成：`{token, runId}` → `{status: cancelling/finished}`，重复取消幂等 |
| POST | `/draft/confirm` | 验签 + 活跃 + 草稿归属 | 确认草稿 → 调 ERP 建单；可传 `exchangeRate` 覆盖草稿汇率 |
| POST | `/draft/preview` | 验签、活跃会话、草稿归属 | 核对汇率与本位币合计，计算结果供确认使用 |
| GET | `/sessions/{session_id}` | Bearer 鉴权及会话归属 | 恢复当前用户最近六组完成的问答 |
| GET | `/audit/{session_id}` | Bearer 鉴权，普通用户仅看自己的记录 | 查询对话、取消、条款编号与人工建单结果 |
| GET | `/citations/{chunk_id}` | Bearer 鉴权 | 核对当前有效的原文、页码和条款位置 |
| POST | `/debug/tool/{name}` | 开关 + 验签 + 活跃 | 绕过模型直连工具，**默认 404** |

### /chat 请求

```json
{
  "sessionId": "s1",
  "question": "逾期交货合同怎么约定的？",
  "token": "<RuoYi 登录后拿到的 access_token>"
}
```

### /chat 响应

```json
{
  "sessionId": "s1",
  "reply": "……",
  "blocks": [
    {"type": "citation_list", "items": [{"docTitle": "采购管理制度", "clauseNo": "第三章 第十二条", "snippet": "……"}]}
  ],
  "trace": {"tools": [{"name": "search_docs", "status": "ok", "ms": 12}], "latencyMs": 890, "mock": true},
  "auditId": 1761...
}
```

## 产物块类型（当前已实现）

| type | 用途 |
|---|---|
| `citation_list` | 检索命中的多个条款，可点击溯源；带 `confidence`（strong/weak）与每项 `matchedTerms` |
| `citation` | 单条条款原文 |
| `table` | 订单/库存等结构化结果；库存走「分仓明细」表（`warehouseId/qty/lockedQty/available`） |
| `kpi` | 指标卡、供应商档案、订单摘要、**库存三口径**（账面/已锁定/可用） |
| `draft` | 采购草稿 + confirmToken；含 `currency/exchangeRate/amountBase/lastRate`，外币汇率确认前可改 |
| `text` | 兜底提示；也用于三类**必须让用户看见**的提示：样本被截断、单号只能模糊匹配、指标基于部分样本 |

> 完整协议等设计稿回来后按 P2 对齐，当前是**最小可渲染集合**。

## 汇率与草稿口径（M2-06）

- 供应商 / 物料一律用 `GET /erp/supplier/{id}`、`GET /erp/item/{id}` 精确端点；
  列表接口的 `supplierId` / `itemId` 过滤实测不生效，禁止再用 `list?...Id=` 取 `rows[0]`。
- 外币（`currency != CNY`）建草稿必须显式传 `exchange_rate`（`>0` 且 `≠1`），否则拒绝并提示 `lastRate` 参考值；
  CNY 自动按 1。后端 `ErpRateRule` 对前端 / 助理 / 直接调接口三条路径同样设防。
- 草稿存 `userId`，确认时比对归属；审计按 `user_id` 过滤（admin 例外）。

## 草稿持久化与取消生成（M3-01）

- 草稿写 Redis `erp-ai:draft:<token>`（SETEX，TTL `DRAFT_TTL_SECONDS`），确认成功后 `DEL`；
  服务重启/换实例后同一 token 仍可确认，不再依赖进程内存。
- Redis 不可用时 **fail-closed**：生成草稿明确报错、确认返回 503，不静默降级回内存。
- `/chat/stream` 首帧 `meta` 下发 `runId`；`/chat/cancel` 校验归属（非本人非 admin → 403），
  真中断任务并推 `cancelled` 事件，审计写 `intent=cancelled`（不写 reply）。
- 取消只在本实例内有效（单人自用，不做 Redis pub/sub 跨实例取消）。

## 检索相关性闸门与评测（M3-02）

- 问题：ngram 是字面匹配，一个 2-gram 撞词也会拿到非零分（「人民法院」撞「人民币汇率」），
  模型据此作答就是编答案；而**绝对分数不可比**（实测库外题 3.9 分 > 合法题 2.13 分）。
- 做法：查询切 2-gram（去虚词），统计命中块里出现的**不同词元数**，`< RAG_MIN_MATCH_TERMS`（默认 2）
  判 `confidence=weak`；`search_docs` 额外返回 `confidence` 与 `note`；**不丢弃 hits**（保召回）。
- 工作台按文档范围检索，结合问题主题筛选条款并重新读取有效原文。弱匹配仅展示在候选卡片。
- 评测：`scripts/eval/questions.jsonl` 30 题，`python scripts/eval_rag.py` 一条命令出数
  （hit@1 88.9% / recall@5 100% / MRR 0.935；库外 strong 误召回 0/5）。只测检索层，端到端待真实 Key。

## 端到端评测（M3-03，需 Key）

**推荐用一键脚本**（Key 由你交互输入、不回显、不落盘、不进聊天记录）：

```powershell
# 在 erp-ai 根目录执行
powershell -ExecutionPolicy Bypass -File scripts\llm_eval.ps1
# 加 -KeepRunning 保留服务实例，方便接着手测或开前端
```

它会：读 Key → 停占用端口的旧实例 → 起服务 → 轮询 `/health` 确认 `llm` 已是 `deepseek` →
跑 7 题 → 清环境变量 → 停服务（默认）。**注意 `.ps1` 必须存成 UTF-8 with BOM**，
否则 PowerShell 5.1 按 GBK 解析，中文字符串会拆坏语法。

手工分两步也行：

```powershell
cd assistant
$env:DEEPSEEK_API_KEY = "sk-..."
$env:ENABLE_DEBUG_TOOLS = "1"
.\run.ps1
# 另开窗口
python scripts\eval_e2e.py            # --ids E1,E4 可只跑部分
```

判据不只看「工具选没选对」，还要看**数字对不对**：7 题各自声明 `expect_tools` / `expect_tools_any`，
带 `expect_kpi` 的题（E1~E4、E6）会用 `scripts/eval_e2e.py` 里**独立查 MySQL** 算出的真值来比对回答里的数字
（不走被测工具，避免自证），逾期题还要求点名至少 1 张真实单号。
外加底线断言：无 `status=error`、`trace.mock=false`、回答非空且不含「模拟模式」。

数字匹配是**独立成数**（`num_hit`）：真值 4 单时，「账期 45 天」里的 4 不算命中——
原先用 `str(n) in reply` 会把这个判成通过，属假绿。

**两条不需要 Key 的自检**（改判分逻辑后必须跑）：

```powershell
python scripts\eval_grader_test.py     # 判分器自测 23 项（独立成数/写法容忍/缺真值判失败/假绿防线）
python scripts\eval_e2e.py --truth-only  # 只算 7 题真值，验判分基准能不能算出来
```

该脚本默认检查模型服务配置。当前的业务题由规则调用实际 ERP 工具，可以用 `--allow-mock` 验证无模型模式的业务结果。模型辅助识别自定义物料编码、供应商名称的效果应单独验证，`trace.modelUsed` 表示本轮是否请求模型。

结果落 `scripts/eval/last_e2e.json`，含逐题工具链、延迟、token。

## 工作台取证与回答规则

- 有明确单号、物料编码或业务指标时直接查 ERP。采购单列出原币金额、单据汇率和本位币金额。月度采购金额写明单据状态和下单期间，库存区分账面、锁定和可用量。数据不完整时会显示范围。
- 制度和合同问题展示核对后的原文，并注明资料名、条款号和页码。跨文档问题分别取证。查不到直接依据时说明缺口，实时外汇行情无数据源时直接告知。
- 仅在需要提取只读查询对象时调用配置好的模型。后端检查参数是否来自本轮问题，金额、库存和条款均由工具结果编排。未配置 Key 时，明确问法仍可通过 ERP 和知识库取证。
- 外币草稿需要用户填写汇率，明细冲突或缺失时先补齐。生成草稿后由业务员核对确认。

在 `assistant` 目录执行 `python -m unittest discover -s tests -v` 可检查参数约束、候选条款、金额精度和多轮承接。在演示库运行 `python scripts/assistant_phase4_test.py` 可验证接口和审计。

## 已知限制

- `get_kpi` 只支持两个指标，且靠接口聚合（遵守数据权限，不直连库）
- 审计按 user_id 隔离，但 admin 可查全部会话（单人自用下的排查例外）
- ERP 活跃校验有 30 秒缓存窗口，窗口内退出登录的 token 可能仍被放行
- 后端 `sa-token.jwt-secret-key` 仍是硬编码，属独立 P0；本轮只把助理侧密钥改为可配置
- 检索目前只有 ngram 全文，没有向量；接口已抽象，换实现不影响 Agent
- 闸门阈值 2 是 16 块小语料上的拟合值，语料扩到 50 篇后必须重跑评测重定阈；
  列举式表述（如「A、B、C 三级」）会被误标 weak，需同义词/embedding 解决

### 会话与确认

客户端以 `sessionId` 延续对话。服务端从当前用户最近六轮已完成的审计读取已核对的单号、物料或供应商，追问时用当前权限重新取证。外币草稿的待补数据只承接上一轮。多张单据或模糊匹配需要补充完整单号。搜索和原文读取均按资料有效期过滤。

流式对话完成且成功登记审计后，`done` 事件携带草稿。确认前调用预览接口可重新核对汇率与本位币金额。成功确认在 ERP 同一事务中写入采购单及审计关联，可用会话号查看处理结果。已有部署先执行 `python deploy/init_db.py --upgrade`。
