<!--
SDD Spec 模板
填写要求：
1. 每个一级标题都要有内容，没有就写「无」，不要删标题
2. FR 编号连续（FR-1、FR-2…），每条只描述一件事
3. AC 必须写成「可被第三方判定真假」的句子，并在同一行标注验证方式
4. 数据变更没想清楚之前，不要进入 reviewed 状态
-->

# M3-01 工作台闭环 — 规格说明

## 0. 元信息

| 项 | 值 |
|---|---|
| 编号 | M3-01 |
| 状态 | done |
| 所属阶段 | M3（P0-7 工作台闭环） |
| 关联路线图项 | P0-7 / docs/06 §5 待办第 1 项 |
| 关联表 | 无新增表；草稿迁 Redis `erp-ai:draft:<token>`，`ai_audit_log` 复用 |
| 关联接口 | `POST /chat/stream`、`POST /chat/cancel`、`POST /draft/confirm`、`GET /health`；沿用 `GET /erp/dashboard/summary` |
| 创建日期 | 2026-11-11 |

> 开工前实测（2026-11-11，非凭记忆）：
> - `assistant/app/tools.py:184` `_DRAFTS` 是**进程内存 dict**，助理重启草稿全丢。
> - `assistant/app/main.py:202` `task.cancel()` 只在**客户端断连**的 `finally` 里触发，没有服务端取消端点，前端也没有取消按钮（`index.vue:97` 只有 `m.cancelled` 显示位，无人写入）。
> - 待办前端 `index.vue:254` computed 已渲染三项，数据源 `GET /erp/dashboard/summary` 已存在（`ErpDashboardController.java:25`）。
>   台账 `落地差距清单.md:39` 写的「新建 `/erp/workbench/todos`」**属重复开发**，本 spec 定案为沿用现有端点。
> - Redis 6379 在跑但**需要密码**（裸 PING 返回 `-NOAUTH`），后端 `application-dev.yml:158` 密码 `ruoyi123`；助理 vendored 依赖原本**没有 redis-py**，本轮装入 `assistant/libs`（8.1.0）。
> - 用户在 2026-11-11 选择题中定案：主攻 A1 工作台闭环 + 顺带更新 `dist/`；**真实 LLM 联调本轮不做**（Key 稍后提供）。

## 1. 背景与问题

助理的「草稿 → 人工确认 → 落库」是写操作唯一入口，但草稿存在进程内存：助理服务重启、崩溃或多实例部署时，用户手里的确认令牌立即失效，且没有任何提示；对话生成也无法主动中止，问错问题只能等它跑完。工作台「今日待办」虽然前端有卡片，但台账曾计划再建一个聚合端点，与现有 `/erp/dashboard/summary` 重复。

## 2. 目标

1. 草稿写入 Redis 并带 TTL，助理**新进程**仍能用同一令牌确认成功（重启不丢）。
2. 生成中的对话可被用户主动取消：服务端真中断任务、SSE 推 `cancelled`、前端显示「已取消」且不再误报服务不可用。
3. 更新真实 `dist/`，使 8081 页面能看到这 6 轮新功能；不新建待办端点。

## 3. 非目标

- 不做真实 DeepSeek 联调（P0-6，用户稍后给 API Key 后单独一轮）。
- 不新建 `/erp/workbench/todos` 或任何待办聚合接口，不重做 `/erp/dashboard/summary`。
- 不做跨实例取消（单人自用；跨进程取消需 Redis pub/sub，超出范围）。
- 不碰有单流程并发行锁、JWT 密钥外置、T0b 成本单价、30 问评测集、开题报告。
- 不上独立向量库、不接平台 API / 爬虫 / 汇率 API（台账 §4 已砍）。

## 4. 场景与用户故事

- 作为业务员，我希望让助理生成采购草稿后，即使助理服务被重启，也能用手里的令牌确认下单，**以便**不因运维动作丢掉待办。
- 作为业务员，我希望问错问题时点「取消生成」立即停掉，**以便**不等待无用工具链、不产生误导性回复。
- 作为业务员，我希望工作台待办数字始终来自真实业务数据，**以便**直接当每日清单用。
- 异常流程：Redis 不可用时，生成草稿必须明确报错，**不允许**静默降级回内存造成「看起来成功、重启就丢」。
- 异常流程：用别人的 runId 取消生成必须 403；伪造 token 必须 401；重复取消同一 runId 必须幂等不报错。

## 5. 功能需求（FR）

| 编号 | 需求 | 优先级 |
|---|---|---|
| FR-1 | 新增 `assistant/app/draft_store.py`：用 redis-py 同步客户端读写 `erp-ai:draft:<token>`，`SETEX` 带 `DRAFT_TTL_SECONDS`，确认成功后 `DEL`；连接参数走环境变量 | P0 |
| FR-2 | `tools.py` 的 `create_po_draft` / `take_draft` / `drop_draft` 改走 `draft_store`，删除内存 dict 与 `_purge_expired()`；`created_at` / `expires_in` 字段保留以兼容 `/draft/confirm` | P0 |
| FR-3 | Redis 不可用时 fail-closed：生成草稿抛明确错误，确认返回 503，**不静默降级**；`/health` 增加 `draftStore` 状态字段 | P0 |
| FR-4 | `POST /chat/stream` 首帧推 `meta` 事件，含 `runId`（uuid）与 `sessionId`；服务端维护 `ACTIVE_RUNS[runId] = {task, userId, sessionId, question, started}` | P0 |
| FR-5 | 新增 `POST /chat/cancel`：统一 `require_user` 验签 + ERP 活跃校验；校验 runId 归属（非本人非 admin → 403）；调用 `task.cancel()`；run 已结束/不存在返回 200 `status=finished`（幂等） | P0 |
| FR-6 | 取消后 SSE 推 `cancelled` 事件，generator 捕获 `asyncio.CancelledError`，**不写正常 reply 审计**，改为写一条 `intent=cancelled` 审计；`finally` 从 `ACTIVE_RUNS` 移除 | P0 |
| FR-7 | `agent.run` 增加可选 `step_delay`，仅在 `ENABLE_DEBUG_TOOLS=1` 且请求带 `stepDelayMs` 时生效，用于验收制造可取消窗口 | P1 |
| FR-8 | 前端 `workbench/index.vue`：生成中显示「取消生成」按钮 → `POST /chat/cancel`；处理 `meta` / `cancelled` 事件，显示「已取消」，不覆盖成「助理服务不可用」；结束释放 `busy` | P0 |
| FR-9 | 待办沿用 `GET /erp/dashboard/summary`，验收脚本核对 summary 字段与前端 computed 三项字段名一致；**不新增接口** | P0 |
| FR-10 | 备份旧 `dist/` 后执行真实前端构建，产物含「取消生成」文本；8081 页面可见 | P0 |
| FR-11 | 既有 3 个助理脚本（smoke / draft / sse）与 M2-06 `assistant_guard_test.py` 保持全绿；13 组 ERP 回归零 FAIL | P0 |

## 6. 数据变更

无（关系库不新增表/列；Redis 新增 `erp-ai:draft:*` 临时键，TTL 到期自动清理）。

| 表 | 变更 | 字段 | 类型 | 可空 | 默认值 | 说明 |
|---|---|---|---|---|---|---|
| 无 | 无 | 无 | 无 | 无 | 无 | `ai_audit_log` 复用，取消时写 `intent='cancelled'` |

**兼容性**：现有数据无需回填。升级前进程内存里的旧草稿会失效，属预期行为（单人自用，草稿 TTL 15 分钟）。

## 7. 接口变更

| 方法 | 路径 | 权限点 | 入参 | 出参 | 说明 |
|---|---|---|---|---|---|
| POST | `/chat/stream` | `require_user` | 原入参 + `stepDelayMs`（可选，仅 debug 生效） | SSE 首帧新增 `meta{runId,sessionId}`，取消时新增 `cancelled{runId}` | 既有事件不变 |
| POST | `/chat/cancel` | `require_user` + runId 归属 | `{token, runId}` | `{ok, runId, status: cancelling/finished}` | 新增 |
| POST | `/draft/confirm` | 不变 | 不变 | 重试返回原订单，未提交且 Redis 异常时 503 | 草稿保存在 Redis，提交结果保存在 ERP |
| GET | `/health` | 无 | 无 | 增加 `draftStore: redis(ok)/error` | 新增字段 |
| GET | `/erp/dashboard/summary` | 不变 | 不变 | 不变 | **沿用，不新建** |

## 8. 权限与数据范围

- `/chat/cancel` 与 `/draft/confirm` 均走 `auth.verify_token`（HS256 验签 + ERP 活跃校验），伪造签名 401。
- run 归属按 `auth.user_id(payload)` 比对 `ACTIVE_RUNS[runId]["userId"]`，admin 例外（与 `/audit` 同口径）。
- 草稿键按 token 随机 uuid 隔离，草稿体内 `userId` 参与确认归属校验；跨用户确认仍 403 且不消费草稿。
- Redis 键统一 `erp-ai:draft:` 前缀，不动后端 Sa-Token 使用的键空间。

## 9. 验收标准（AC）

- **AC-1** 生成草稿后 Redis 存在 `erp-ai:draft:<token>` 且 TTL 在 (0, 900] 区间｜验证：`scripts/assistant_workbench_test.py#redis_key_exists`
- **AC-2** 启动**第二个助理进程**（8002，空内存）能用同一 token 成功确认落库，证明草稿不依赖进程内存｜验证：`scripts/assistant_workbench_test.py#cross_process_draft`
- **AC-3** 确认成功后清理 Redis 草稿，同一提交人重试返回原订单。并发确认只新增一张订单。验证使用 `scripts/assistant_draft_test.py` 和 `scripts/assistant_workbench_test.py`
- **AC-4** 跨用户确认仍 403 且草稿未被消费｜验证：`scripts/assistant_workbench_test.py#cross_user_403`
- **AC-5** `/health` 返回 `draftStore=redis(ok)`；连到错误 Redis 端口的助理实例 `draftStore=error`，且生成草稿明确报错、不静默成功｜验证：`scripts/assistant_workbench_test.py#fail_closed`
- **AC-6** `/chat/stream` 首个 SSE 事件是 `meta`，含非空 `runId` 与 `sessionId`｜验证：`scripts/assistant_workbench_test.py#meta_first_frame`
- **AC-7** 带 `stepDelayMs` 发起流后调用 `/chat/cancel`，任务被真中断：收到 `cancelled` 事件、无 `done` 事件、无正常 reply 审计｜验证：`scripts/assistant_workbench_test.py#cancel_interrupts`
- **AC-8** 取消写一条 `intent=cancelled` 审计，且 `ACTIVE_RUNS` 被清理（重复取消返回 `finished`）｜验证：`scripts/assistant_workbench_test.py#cancel_audit_and_idempotent`
- **AC-9** 伪造 token 调 `/chat/cancel` 返回 401；用他人 token 取消本人 run 返回 403｜验证：`scripts/assistant_workbench_test.py#cancel_auth`
- **AC-10** 不取消的正常流仍收到 `done` 并写审计，既有 `assistant_sse_test.py` 全绿｜验证：`scripts/assistant_workbench_test.py#normal_stream_unchanged` + `scripts/assistant_sse_test.py`
- **AC-11** 前端构建产物含「取消生成」与 `cancelled` 事件处理，且真实 `dist/` 已更新（备份存在）｜验证：`scripts/assistant_workbench_test.py#dist_updated`
- **AC-12** `/erp/dashboard/summary` 返回字段覆盖前端 computed 三项（超期未入库 / 待审核采购单 / 待过账入库单），且**不存在** `/erp/workbench/todos` 新端点｜验证：`scripts/assistant_workbench_test.py#todos_no_duplicate`
- **AC-13** 既有 3 个助理脚本 + `assistant_guard_test.py` 全绿，13 组 ERP 回归零 FAIL｜验证：`scripts/assistant_workbench_test.py --with-regression`
- **AC-14** `sdd_check.py --all` 全 PASS、`py_compile` OK、文档断链 0｜验证：最终自检命令

## 10. 风险与回滚

| 风险 | 影响 | 应对 |
|---|---|---|
| Redis 密码/端口与后端不一致 | 草稿全链路不可用 | 配置默认对齐 `application-dev.yml`（127.0.0.1:6379 / ruoyi123 / db0），均可用环境变量覆盖；`/health` 暴露状态 |
| `task.cancel()` 后 generator 抛 `CancelledError` 未捕获 | SSE 连接异常断开、前端误报「服务不可用」 | generator 显式捕获并推 `cancelled` 事件；前端先处理 cancelled 再释放 busy |
| 取消后仍写正常 reply 审计 | 审计里出现没发生的回答 | 取消分支写 `intent=cancelled`，不写 reply/blocks |
| 真实 `dist/` 构建清空旧产物 | 页面回滚困难 | 先 `cp -r dist dist-backup-20261111`，验证产物内容后再收口 |
| redis-py 装入 vendored libs 后换机器失效 | 依赖缺失 | `assistant/README.md` 写明安装命令与环境键；`requirements.txt` 由 P2-3 单独排期 |

**回滚方案**：代码层把 `draft_store` 调用换回内存 dict 即可恢复旧行为（改动集中在 `tools.py` 三处）；数据层 Redis 键 TTL 自动过期，无需人工清理；前端用备份 `dist-backup-20261111` 覆盖回 `dist/`。

## 11. 开放问题

无。D1（草稿用 Redis，不做双写）、D2（不新建待办端点）、D3（取消只做单实例）、D4（本轮不做真实 LLM 联调）均已在 2026-11-11 选择题与本节定案。
