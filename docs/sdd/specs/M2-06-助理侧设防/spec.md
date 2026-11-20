<!--
SDD Spec 模板
填写要求：
1. 每个一级标题都要有内容，没有就写「无」，不要删标题
2. FR 编号连续（FR-1、FR-2…），每条只描述一件事
3. AC 必须写成「可被第三方判定真假」的句子，并在同一行标注验证方式
4. 数据变更没想清楚之前，不要进入 reviewed 状态
-->

# M2-06 助理侧设防 — 规格说明

## 0. 元信息

| 项 | 值 |
|---|---|
| 编号 | M2-06 |
| 状态 | done |
| 所属阶段 | M2（业务模块收口后的助理侧一组） |
| 关联路线图项 | `docs/落地差距清单.md` P1-4 汇率设防、P1-3 权限 5 洞；ROADMAP M3-1 前置 |
| 关联表 | `po_order`、`so_order`、`md_supplier`、`md_item`、`ai_audit_log`（只读，不改结构） |
| 关联接口 | `POST /erp/po`、`POST /erp/so`；助理 `POST /chat`、`POST /chat/stream`、`POST /draft/confirm`、`GET /audit/{session}`、`POST /debug/tool/{name}` |
| 创建日期 | 2026-11-11 |

> **收口记录（2026-11-11 第五轮）**：AC-1~16 全部通过，`assistant_guard_test.py` 38 项全 OK、
> 含回归 50/50 全 OK、13 组既有回归零 FAIL、`sdd_check.py --all` 5 个 spec 全 PASS。详见 [tasks.md](tasks.md)。

> 开工前实测（2026-11-11，非凭记忆）：
> 1. `GET /erp/supplier/list?supplierId=3000002` 返回 `total=50` 且首行是 `3000001/CNY`——**`supplierId` 过滤不生效**；
>    `GET /erp/item/list?itemId=1000003` 返回 `total=200` 且首行是 `1000001`——**`itemId` 过滤不生效**。
>    后果：`assistant/app/tools.py#create_po_draft` 把用户指定的 USD 供应商静默换成第一家 CNY 供应商、
>    把明细物料静默换成第一个物料。`scripts/assistant_draft_test.py` 基线单 `PO2026111145947138` 落库为
>    `supplier_id=3000001, currency=CNY` 即是证据（脚本请求的是 3000002/USD）。
> 2. `assistant/app/main.py:213` 确认草稿时硬编码 `"exchangeRate": 1`；后端 `PurchaseOrderService.java:79`
>    对缺省汇率兜底 `BigDecimal.ONE` → 外币单必然造出 `rate=1` 脏单（`erp_currency_check.py` 的判脏口径）。
> 3. 助理侧 5 洞：`main.py:31` CORS `*`；`main.py:56-64` JWT 只 base64 不验签；
>    `main.py:231` `/audit/{session}` 无鉴权；`main.py:247` `/debug/tool/{name}` 裸奔；
>    `tools.py:200` 草稿存 `userId` 但 `main.py:201` 确认时不校验归属。
> 4. 后端 JWT 实测为标准 HS256（`{"alg":"HS256","typ":"JWT"}` + `hmac(secret, header.payload)`），
>    用 `sa-token.jwt-secret-key` 直接验签成立 → 助理侧可零成本本地验签。

## 1. 背景与问题

M2 的六个业务模块已收口，但助理侧仍停留在「骨架联调」状态：工具链对 ERP 的主数据查询用了两个不生效的过滤参数，
导致草稿的供应商与物料被静默替换；草稿确认链路汇率硬编码 1，后端又对缺省汇率兜底 1，外币订单金额口径会被污染；
同时助理服务的 token 只是 base64 解出 userId 用于审计，任何人伪造一个 base64 串就能调所有接口、看别人的审计、
甚至确认别人的草稿。题目是「基于 RAG 与大语言模型的 ERP 智能助理」，助理侧的数据正确性与最小安全边界必须落地。

## 2. 目标

1. 助理生成的采购草稿，供应商 / 币种 / 明细物料与用户指定值完全一致，落库后 DB 可核对。
2. 外币订单无论从前端、助理草稿还是直接调 ERP 接口创建，都必须显式携带有效汇率；`erp_currency_check.py` 保持 8 项全 OK。
3. 助理所有带 token 的入口都校验 JWT 签名与 ERP 活跃状态，草稿 / 审计按用户归属隔离，调试端点默认关闭，CORS 收敛白名单。

## 3. 非目标

- **不新增/修改任何数据库表或列**（本轮纯代码 + 校验规则）。
- 不做 P0-7（草稿持久化 Redis、`/erp/workbench/todos`、取消生成），单独立项；本轮草稿仍是进程内存。
- 不做 P0-6 真实 DeepSeek 联调（需要 API Key），本轮继续 mock 链路。
- 不建汇率表、不接汇率 API（需求基线 §5 明令范围外）；汇率一律人工手填 + 带出上次值。
- 不建角色体系 / 字段级隐藏（D21 单人自用），不修后端 `jwt-secret-key` 硬编码这个独立 P0。
- 不更新真实 `dist/`（仍只做独立 outDir 构建验证），不提交三仓库。

## 4. 场景与用户故事

- 作为采购员，我希望对 USD 供应商「供应商002」下 3 个物料的采购单时，助理草稿显示的就是这家供应商和这些物料，
  以便确认后落库的数据不用再手工改。
- 作为采购员，我希望给外币供应商建草稿时助理明确提示「请提供汇率」并给出上次用过的汇率，
  以便本位币金额从一开始就是对的。
- 作为采购员，我希望在确认草稿前能改一次汇率，以便汇率变了不用重新走一遍对话。
- 作为系统使用者，我不希望别人拿一个伪造的 token 就能看我的对话审计、或确认我未提交的草稿。
- 异常流程：有人用合法签名但已在 ERP 退出的 token、或用另一个账号的 token 确认我的草稿，都应被拒绝且不产生落库。

## 5. 功能需求（FR）

| 编号 | 需求 | 优先级 |
|---|---|---|
| FR-1 | 助理主数据查询改用按主键精确端点 `GET /erp/supplier/{id}`、`GET /erp/item/{id}`；不存在（`data=null`）时抛可读 `ToolError`，不得退回取列表首行 | P0 |
| FR-2 | `create_po_draft` 新增可选入参 `exchange_rate`；CNY 供应商自动 `1`；非 CNY 供应商必须显式提供且 `>0` 且 `≠1`，否则拒绝生成草稿并说明原因 | P0 |
| FR-3 | 草稿返回 `currency` / `exchangeRate` / `amountBase` / `lastRate`（该供应商最近一张采购订单的汇率，无历史则 `null`），供前端确认前展示与参考 | P1 |
| FR-4 | `POST /draft/confirm` 不再硬编码汇率，使用草稿汇率；允许 `ConfirmRequest.exchangeRate` 覆盖，覆盖值同样遵守 FR-2 的外币规则 | P0 |
| FR-5 | 前端草稿块展示币种 / 汇率 / 本位币金额，外币草稿提供汇率输入并把值随确认请求提交 | P1 |
| FR-6 | 后端 `PurchaseOrderService.create()` / `SalesOrderService.create()` 增加统一校验：按「入参币种优先、档案币种兜底」确定最终币种；非 CNY 时必须显式传 `exchangeRate` 且 `>0` 且 `≠1`，否则抛业务异常且不落库；CNY 允许缺省按 1 处理 | P0 |
| FR-7 | 新增 `verify_token()`：HS256 验签（密钥走 `ERP_JWT_SECRET` 环境变量，与后端 `sa-token.jwt-secret-key` 对齐）+ 向 ERP 校验 token 仍活跃（带短 TTL 缓存）；验签或活跃校验失败返回 401 | P0 |
| FR-8 | `/chat`、`/chat/stream`、`/draft/confirm`、`/audit/{session}`、`/debug/tool/{name}` 全部走 FR-7；`decode_user()` 不再接受未验签 token | P0 |
| FR-9 | `/draft/confirm` 校验 `draft.userId == 当前用户 userId`，不匹配返回 403 且不消费草稿 | P0 |
| FR-10 | `/audit/{session}` 按 `user_id` 过滤（admin 可查全部），越权返回空集而非他人数据 | P0 |
| FR-11 | `/debug/tool/{name}` 默认关闭（返回 404）；仅当 `ENABLE_DEBUG_TOOLS=1` 时开放且必须验签 | P0 |
| FR-12 | CORS 由 `*` 改为环境变量 `ALLOWED_ORIGINS` 白名单，默认仅本机开发源；`allow_credentials` 保持 false | P1 |

## 6. 数据变更

无。本轮不新增表、不新增列、不写迁移 SQL。

| 表 | 变更 | 字段 | 类型 | 可空 | 默认值 | 说明 |
|---|---|---|---|---|---|---|
| 无 | 无 | 无 | 无 | 无 | 无 | `po_order` / `so_order` 仅新增写入前的校验规则 |

**兼容性**：无需回填。历史 USD 单已由 `data/sql/fix_exchange_rate.sql` 修为 7.12；本轮校验只作用于新建单，不改历史数据。

## 7. 接口变更

| 方法 | 路径 | 权限点 | 入参 | 出参 | 说明 |
|---|---|---|---|---|---|
| POST | `/erp/po` | `erp:po:add` | 新增校验：`currency` / `exchangeRate` | 不变 | 非 CNY 缺汇率或汇率=1 时拒绝 |
| POST | `/erp/so` | `erp:so:add` | 同上 | 不变 | 同上 |
| POST | `/debug/tool/create_po_draft` | 验签 + 调试开关 | 新增 `args.exchange_rate` | 草稿新增 `currency/exchangeRate/amountBase/lastRate` | 精确主数据 |
| POST | `/draft/confirm` | 验签 + 归属校验 | 新增可选 `exchangeRate` | 不变 | 汇率不再硬编码 1 |
| GET | `/audit/{session}` | 验签 + user_id 归属 | 新增 `token` | 不变 | 越权返回空集 |
| POST | `/debug/tool/{name}` | 验签 + `ENABLE_DEBUG_TOOLS=1` | 不变 | 关闭时 404 | 默认关闭 |
| POST | `/chat`、`/chat/stream` | 验签 | 不变 | 不变 | 无效 token 401 |

## 8. 权限与数据范围

- **身份**：token 必须同时满足「HS256 签名正确」与「ERP 仍认可该 token」。Sa-Token JWT 的 payload 不含 `exp`，
  过期/踢下线由 ERP + Redis 管理，因此仅有本地验签不足，必须向 ERP 做一次活跃校验（结果按 token 缓存 30 秒）。
- **草稿**：`draft.userId` 与当前 token 的 `userId` 必须相等；草稿令牌仍一次性、TTL 900 秒。
- **审计**：默认 `where session_id=%s and user_id=%s`；`userName == 'admin'` 时可查该 session 全部记录。
- **调试端点**：默认关闭；开启后仍需验签，不引入超管权限，ERP 调用继续透传用户 token。
- **数据权限**：所有 ERP 查询仍透传用户 token，由后端 `@DataPermission` / `@SaCheckPermission` 决定可见范围，助理侧不绕过。

## 9. 验收标准（AC）

- **AC-1** 对 USD 供应商 `3000002` 生成草稿时，草稿 `supplierId=3000002`、`currency='USD'`，明细 `itemId` 与请求逐一相等；确认落库后 DB 的 `supplier_id` / `currency` / `po_order_item.item_id` 与请求完全一致｜验证：`scripts/assistant_guard_test.py#draft_exact_match`
- **AC-2** 外币供应商不传 `exchange_rate` 时 `create_po_draft` 返回可读错误且不产生草稿令牌；直接 `POST /erp/po` 传 USD 且不传汇率返回业务失败且订单总数不变｜验证：`scripts/assistant_guard_test.py#rate_required`
- **AC-3** 传 `exchange_rate=7.12` 后草稿含该值，确认落库 `exchange_rate=7.12`、`amount_base = ROUND(total_amount*7.12,4)`｜验证：`scripts/assistant_guard_test.py#rate_persist`
- **AC-4** CNY 供应商不传汇率时自动按 1 落库，且不被双币守门判为脏单｜验证：`scripts/assistant_guard_test.py#cny_default`
- **AC-5** 汇率取 `0` / 负数 / `1` / 非数字，助理与后端两条路径均拒绝且零落库｜验证：`scripts/assistant_guard_test.py#rate_invalid`
- **AC-6** 外币供应商草稿返回 `lastRate`（该供应商最近一张采购订单的汇率），前端草稿块可见｜验证：`scripts/assistant_guard_test.py#rate_suggestion`
- **AC-7** `/draft/confirm` 传 `exchangeRate` 可覆盖草稿汇率并正确落库；覆盖为非法值被拒且草稿不被消费｜验证：`scripts/assistant_guard_test.py#rate_override`
- **AC-8** `scripts/erp_currency_check.py` 8 项全 OK，`po_order` / `so_order` 外币 `rate=1` 残留均为 0｜验证：`scripts/erp_currency_check.py`
- **AC-9** 篡改签名的 token 调 `/chat`、`/draft/confirm`、`/audit/{session}`、`/debug/tool/{name}` 全部返回 401｜验证：`scripts/assistant_guard_test.py#forged_token`
- **AC-10** 合法签名但 ERP 已失效的 token（退出登录后）返回 401｜验证：`scripts/assistant_guard_test.py#inactive_token`
- **AC-11** 用户 A 的草稿用用户 B 的合法 token 确认返回 403，且草稿仍可被 A 正常确认（未被消费）｜验证：`scripts/assistant_guard_test.py#draft_owner`
- **AC-12** 用户 B 查询 A 的 session 返回 0 行；A 本人查询可见自己的记录；admin 可见｜验证：`scripts/assistant_guard_test.py#audit_scope`
- **AC-13** 未设 `ENABLE_DEBUG_TOOLS` 时 `/debug/tool/{name}` 返回 404；开启后伪造 token 仍 401、合法 token 200｜验证：`scripts/assistant_guard_test.py#debug_gate`
- **AC-14** 白名单外 Origin 的预检请求不返回 `Access-Control-Allow-Origin`；白名单内返回对应源｜验证：`scripts/assistant_guard_test.py#cors_policy`
- **AC-15** 既有 `assistant_smoke_test.py` / `assistant_draft_test.py` / `assistant_sse_test.py` 全绿，SSE 事件序列仍为 `step_start → step_end → block → done`｜验证：`scripts/assistant_guard_test.py#legacy_scripts` + `scripts/assistant_sse_test.py`
- **AC-16** 12 组 ERP 回归零 FAIL；`mvn package` BUILD SUCCESS；`vite build` 独立 outDir EXIT=0；`vitest` 16 项全绿；`sdd_check.py --all` 全 PASS｜验证：`scripts/assistant_guard_test.py#regression` + 构建日志

## 10. 风险与回滚

| 风险 | 影响 | 应对 |
|---|---|---|
| 后端新增外币汇率校验挡住既有回归脚本 | 回归大面积 FAIL | 开工前实测 8 个回归脚本均显式传 `"currency":"CNY","exchangeRate":1`，CNY 路径豁免；跑完 12 组回归确认 |
| 助理每次请求多一次 ERP 活跃校验 | 延迟上升 | 按 token 缓存 30 秒；`/health` 与 `/tools` 不校验 |
| JWT 密钥与后端不一致 | 全链路 401 | `ERP_JWT_SECRET` 默认值对齐 `application.yml`，文档写明换密钥需两边同步；验收脚本先做验签自检 |
| 精确端点需要 `erp:supplier:query` / `erp:item:query` 权限 | 低权限账号助理不可用 | 由 ERP 返回可读错误，不绕过权限；验收用 admin 与 test 各测一次 |
| `/debug/tool` 默认关闭 | 既有 3 个助理验收脚本依赖 | 脚本改为传合法 token，并在启动助理服务时显式 `ENABLE_DEBUG_TOOLS=1`；另单独验证「未开启时 404」 |

**回滚方案**：数据层面无变更，无需回滚；代码层面按文件级还原（`PurchaseOrderService.java`、`SalesOrderService.java`、
`assistant/app/main.py`、`assistant/app/tools.py`、`assistant/app/config.py`、`assistant/app/agent.py`、
`vendor/plus-ui/src/views/erp/workbench/index.vue`），重新打包 jar / 重启 8000 即可回到基线；
本轮新建的验收脚本与 SDD 目录可独立删除。

## 11. 开放问题

- 无。D1（汇率是否允许 1）按 `erp_currency_check.py` 既有判脏口径定案：**外币汇率不允许 1**；
  D2（活跃校验方式）定案：**本地 HS256 验签 + ERP 轻量接口活跃校验 + 30 秒缓存**；
  D3（debug 端点）定案：**默认关闭，环境变量显式开启且验签**。
