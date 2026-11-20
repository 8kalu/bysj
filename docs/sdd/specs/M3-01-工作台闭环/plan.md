<!--
SDD Plan 模板
Spec 通过评审（reviewed）之后才写这个文件。
重点写「影响面」和「为什么不用别的方案」——半年后你会感谢自己。
-->

# M3-01 工作台闭环 — 技术方案

## 1. 方案概述

改三处：助理侧新增 `draft_store.py` 把草稿从进程内存迁到 Redis（SETEX + TTL，确认后 DEL）；`/chat/stream` 引入 `runId` 与 `ACTIVE_RUNS` 注册表并新增 `/chat/cancel`，让生成可被服务端真中断；前端工作台加「取消生成」按钮并处理 `meta` / `cancelled` 事件。待办沿用现有 `/erp/dashboard/summary`，**不新增端点**；最后备份并更新真实 `dist/`。关系库零变更、后端 jar 不动。

## 2. 影响面

| 层 | 文件/对象 | 改动类型 |
|---|---|---|
| 数据库 | 无 | 零变更（关系库） |
| Redis | `erp-ai:draft:<token>` | 新增临时键空间（TTL 900s） |
| Python 依赖 | `assistant/libs/redis*` | 新增 vendored redis-py 8.1.0 |
| 助理配置 | `assistant/app/config.py` | 新增 REDIS_* / DRAFT_KEY_PREFIX 配置项 |
| 助理存储 | `assistant/app/draft_store.py` | 新增 |
| 助理工具 | `assistant/app/tools.py` | 草稿读写三处改走 Redis，删 `_DRAFTS` / `_purge_expired` |
| 助理路由 | `assistant/app/main.py` | `chat/stream` 加 meta + run 注册表 + CancelledError 分支；新增 `/chat/cancel`；`/health` 加 `draftStore`；confirm 加 503 |
| Agent | `assistant/app/agent.py` | `run()` 增加可选 `step_delay`（debug 专用） |
| 前端页面 | `vendor/plus-ui/src/views/erp/workbench/index.vue` | `ask()` / `handleEvent()` / `cancelGenerate()` + 模板按钮 |
| 前端产物 | `vendor/plus-ui/dist/` | 备份后真实构建更新 |
| 权限菜单 | 无 | 复用 `require_user`，不新增权限点 |
| 定时/异步 | `ACTIVE_RUNS`（进程内 dict） | 新增，随 run 结束清理 |

## 3. 关键设计决策

### 决策 1：草稿用 redis-py 同步客户端，不做内存双写

- **选择**：`draft_store.py` 用 `redis.Redis(...)` 同步 API，键 `erp-ai:draft:<token>`，`setex` 写入，`get` 读取，`delete` 消费；`tools.py` 三处直接调用，删除 `_DRAFTS` 内存 dict。
- **理由**：Redis 6379 本就在跑（后端 Sa-Token 依赖它），实测需密码 `ruoyi123`（与 `application-dev.yml:158` 一致）；同步 API 与项目现有 `db.py`（pymysql 同步）风格一致，命令都是毫秒级本地调用，不值得为它引入 async 依赖。
- **否掉的方案**：① 自己写 RESP socket 客户端（重复造轮子、易错）；② 内存 + Redis 双写（两份状态会不一致，重启后内存缺失仍是 bug）；③ 存 MySQL 草稿表（要新表 + 定时清理，比 Redis TTL 重）。
- **代价**：新增 vendored 依赖；Redis 挂了草稿链路不可用 → 用 fail-closed 明确报错，不静默降级。

### 决策 2：不新建 `/erp/workbench/todos`

- **选择**：待办继续读 `GET /erp/dashboard/summary`，验收只核对字段一致性。
- **理由**：实测 `ErpDashboardController.java:25` 已存在、`index.vue:254` computed 已渲染三项（超期未入库 / 待审核采购单 / 待过账入库单）。台账里「新建 todos 端点」是早期设计遗留，重做会违反用户「不能重复开发」。
- **否掉的方案**：新建一个聚合端点再改前端指向（纯重复劳动，还多一处要维护）。
- **代价**：台账 P0-7 描述需同步修正，避免以后又捡回来。

### 决策 3：取消走进程内 runId 注册表，不做跨实例取消

- **选择**：`ACTIVE_RUNS[runId] = {task, userId, sessionId, question, started}`，`/chat/cancel` 验签 + 归属后 `task.cancel()`；generator 捕获 `CancelledError` 推 `cancelled` 事件并写一条 `intent=cancelled` 审计。
- **理由**：单人自用、助理单实例；SSE 连接本来就和发起实例绑定，跨实例取消需 Redis pub/sub 与分布式状态，超出需求基线。
- **否掉的方案**：① 前端直接 `AbortController.abort()`（服务端任务仍继续跑、工具已执行、审计误写）；② Redis pub/sub 广播（复杂度换不来单人场景收益）。
- **代价**：多实例部署时只能取消本实例的 run；已在 spec §3 列为非目标。

### 决策 4：`stepDelayMs` 只在 debug 开关下生效

- **选择**：`ChatRequest` 加可选 `stepDelayMs`，仅当 `ENABLE_DEBUG_TOOLS=1` 时传给 `agent.run`，在 `step_start` 之后 sleep。
- **理由**：mock 链路太快，没有可取消窗口，验收脚本无法稳定证明「执行中被中断」；加一个受开关保护的测试钩子比改 llm.py 或 mock 服务更干净。
- **否掉的方案**：在 `llm.py` 里永久 sleep（污染真实链路）、用 monkeypatch 注入慢工具（脚本跨进程不好做）。
- **代价**：多一个 debug 参数，生产默认关闭。

### 决策 5：真实 `dist/` 先备份再构建

- **选择**：`cp -r dist dist-backup-20261111` → `pnpm build:prod` → 检查产物含「取消生成」→ 记录备份路径。
- **理由**：用户本轮明确选了「更新 dist/」，且旧产物是 10-20 的、已落后 6 轮；之前只做独立 outDir 验证导致 8081 一直是旧页面。
- **否掉的方案**：只复制独立 outDir 产物不删旧 chunk（会造成 `dist/assets` 里新旧混杂、体积膨胀）。
- **代价**：构建会清空旧 assets，靠备份兜底。

## 4. 实施步骤

1. 装 redis-py 到 `assistant/libs`；`config.py` 增 REDIS 配置；新建 `draft_store.py`。
2. `tools.py` 草稿三处改走 Redis，删内存 dict；`agent.py` 加 `step_delay`。
3. `main.py`：`meta` 首帧 + `ACTIVE_RUNS` + `/chat/cancel` + CancelledError 分支 + `/health.draftStore` + confirm 503。
4. 前端 `workbench/index.vue`：模板按钮、`ask()` 带 runId、`handleEvent` 处理 meta/cancelled、`cancelGenerate()`。
5. 写 `scripts/assistant_workbench_test.py`（含 8002 新进程、8003 坏 Redis 实例），跑验收 + 13 组回归 + 既有助理脚本。
6. 备份并更新真实 `dist/`，跑 vitest / vite build 验证。
7. 同步 `落地差距清单.md` §11、`PROGRESS.md`、`ROADMAP.md`、`README.md`、`assistant/README.md`、spec/tasks 状态、工作区日志。

## 5. 测试策略

| AC | 验证方式 | 覆盖点 |
|---|---|---|
| AC-1~3 | `assistant_workbench_test.py#redis_key_exists / #cross_process_draft / #draft_consumed` | Redis 键、TTL、跨进程确认、消费后删除 |
| AC-4~5 | `#cross_user_403 / #fail_closed` | 归属、坏 Redis 实例 fail-closed |
| AC-6~10 | `#meta_first_frame / #cancel_interrupts / #cancel_audit_and_idempotent / #cancel_auth / #normal_stream_unchanged` | SSE 事件、真中断、审计、鉴权、正常流不变 |
| AC-11~12 | `#dist_updated / #todos_no_duplicate` | 产物内容、待办端点不重复 |
| AC-13~14 | `--with-regression` + `sdd_check --all` + `py_compile` + 断链 | 全量回归与静态检查 |

**回归范围**：助理侧 4 个脚本（smoke / draft / sse / guard）+ 13 组 ERP 回归（采购 / 销售 / 出库 / 红冲 / 并发 / 出库并发 / 权限 / 入库权限 / CRUD / 双币守门 / 对账单 / 调拨 / 无单）+ `vitest`。后端 jar 本轮不改，回归主要为确认助理改动未污染 ERP 数据。

## 6. 风险

| 风险 | 触发条件 | 应对 |
|---|---|---|
| Redis 密码写死导致换环境失败 | 换机器 / 改密码 | 环境变量 `REDIS_PASSWORD` 等可覆盖，README 写明 |
| 8002/8003 测试实例端口被占或没退干净 | 脚本异常退出 | 脚本 `finally` terminate + 端口探测，复用随机端口 |
| 取消发生在 runner 已结束时 | 用户点太晚 | 幂等返回 `finished`，前端按 cancelled 事件判断，不报错 |
| `dist/` 构建被安全策略拦截清空 assets | `pnpm build:prod` emptyOutDir | 先备份；若被拦截则改用构建到独立 outDir 再覆盖复制 |

## 7. 工作量估算

| 项 | 预估 | 说明 |
|---|---|---|
| 后端（Java） | 0 | 本轮不动 jar |
| 助理（Python） | 中 | 1 个新模块 + 3 个文件改动 |
| 前端 | 小 | 单页面 4 处 |
| 数据 | 0 | 零 DDL |
| 测试 | 中 | 新验收脚本含子进程管理与 14 个 AC |
