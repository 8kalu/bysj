<!--
SDD Plan 模板
Spec 通过评审（reviewed）之后才写这个文件。
重点写「影响面」和「为什么不用别的方案」——半年后你会感谢自己。
-->

# M2-06 助理侧设防 — 技术方案

## 1. 方案概述

改三处：后端 Java 在采购/销售订单落库前加「非 CNY 必须显式有效汇率」的统一校验；
助理 Python 把主数据查询换成按主键精确端点、让草稿携带真实币种与汇率、`/draft/confirm` 不再硬编码 1，
并给所有带 token 的入口加 HS256 验签 + ERP 活跃校验 + 归属隔离；前端工作台草稿块展示并可编辑汇率。
不改任何表结构，不引入新服务，验签密钥与后端 `sa-token.jwt-secret-key` 同源。

## 2. 影响面

| 层 | 文件/对象 | 改动类型 |
|---|---|---|
| 数据库 | 无 | 无 |
| 后端实体 | 无 | 无 |
| 后端 Service | `PurchaseOrderService.java`、`SalesOrderService.java` | `create()` 落库前加汇率校验（新增私有方法） |
| 后端接口 | `POST /erp/po`、`POST /erp/so` | 行为变更（非法入参由静默兜底改为拒绝），入出参结构不变 |
| 助理 | `assistant/app/config.py` | 新增 `ERP_JWT_SECRET` / `ALLOWED_ORIGINS` / `ENABLE_DEBUG_TOOLS` |
| 助理 | `assistant/app/auth.py`（新建） | HS256 验签 + ERP 活跃校验 + 缓存 + `require_user()` |
| 助理 | `assistant/app/tools.py` | 精确端点、`exchange_rate` 入参、草稿新增 4 个字段、上次汇率查询 |
| 助理 | `assistant/app/main.py` | CORS 白名单、各路由鉴权、confirm 汇率与归属、audit 过滤、debug 开关 |
| 助理 | `assistant/app/agent.py` | 草稿产物块新增汇率字段；SYSTEM_PROMPT 补一条外币需提供汇率 |
| 前端页面 | `vendor/plus-ui/src/views/erp/workbench/index.vue` | 草稿块显示币种/汇率/本位币，外币可编辑汇率并随确认提交 |
| 权限菜单 | 无 | 不新增菜单权限点 |
| 定时/异步 | 无 | 无 |

## 3. 关键设计决策

### 决策 1：主数据精确查询用 `GET /erp/{supplier|item}/{id}`，不改后端 BO

- **选择**：`tools.py` 里两处 `list?...Id=` 换成 `/{id}`，`data` 为 `null` 时抛 `ToolError`。
- **理由**：实测 `MdSupplierBo` / `MdItemBo` 没有 `supplierId` / `itemId` 查询字段，list 的这两个参数被静默忽略，
  返回全表首行；精确端点是 Controller 已有的 `@GetMapping("/{id}")`，读出来就是目标对象。
- **否掉的方案**：给两个 BO 补 `supplierId` / `itemId` 字段 + 改 Mapper —— 要动 jar、要重新打包、影响面更大，
  且 `/{id}` 语义更准确（不存在时 `data=null` 可直接判错）。
- **代价**：多一次 HTTP（原 list 也是一次）；依赖 `erp:supplier:query` / `erp:item:query` 权限，与 list 相同。

### 决策 2：汇率设防分三层，守门口径沿用 `erp_currency_check.py`

- **选择**：① 后端 `create()` 硬校验；② 助理草稿外币必填 + 带出上次值；③ 前端确认前可编辑。
  判定规则统一：**最终币种 ≠ CNY 时，`exchangeRate` 必须显式提供、`>0` 且 `≠1`**；CNY 缺省按 1。
- **理由**：`erp_currency_check.py` 已把 `currency <> 'CNY' AND exchange_rate = 1` 定义为脏单；
  修掉「造脏单的入口」而不是只在助理侧打补丁，任何调用方都绕不过去。
- **否掉的方案**：接汇率 API / 建汇率表 —— 需求基线 §5 明令范围外；自动取上次汇率直接落库 —— 汇率会变，
  必须人工手填（需求基线「录入时手填，按往来单位档案币种带出上次值」），所以只做**建议值展示**，不自动采用。
- **代价**：外币草稿必须多一轮交互（用户提供汇率），这是合规口径的必要成本。

### 决策 3：token 校验 = 本地 HS256 验签 + ERP 活跃校验（带 30 秒缓存）

- **选择**：`auth.verify_token()` 先用 `hmac.new(secret, f"{h}.{p}", sha256)` 校验签名，
  再带 token 调一次 ERP 轻量只读接口确认仍活跃；结果按 token 哈希缓存 30 秒。
- **理由**：实测后端 JWT 是标准 HS256，直接验签成立，零成本挡住伪造；
  但 payload 无 `exp`（keys 只有 `loginId/rnStr/clientid/userId/userName/deptId/...`），过期与踢下线由
  Sa-Token + Redis 管理，**只验签挡不住已退出登录的合法 token**，所以必须让权威方 ERP 确认一次。
- **否掉的方案**：只在助理侧复制 Redis 里的 Sa-Token 会话状态 —— 耦合内部实现、易错；
  每次请求都校验不缓存 —— 白白翻倍 ERP 请求。
- **代价**：缓存窗口内（30s）退出登录可能仍被放行；单人自用可接受，文档写明。

### 决策 4：`/debug/tool/{name}` 默认关闭而不是加权限点

- **选择**：`ENABLE_DEBUG_TOOLS=1` 才注册可用，否则 404；开启后仍强制验签。
- **理由**：调试端点的作用是绕过模型直连工具，生产不需要；「默认不存在」比「存在但鉴权」更稳。
- **否掉的方案**：新增 `assistant:debug` 权限点 —— 项目是单人自用、不建角色体系（D21），多一个权限点没有收益。
- **代价**：既有 3 个助理验收脚本需要在启动服务时显式开启；已在 AC-13/AC-15 覆盖。

### 决策 5：草稿归属与审计范围按 `userId` 隔离，admin 例外

- **选择**：confirm 比对 `draft.userId`；audit 查询带 `and user_id = %s`，`userName == 'admin'` 时不带该条件。
- **理由**：G4 要求写明数据范围；单人自用下 admin 是开发者本人，保留排查能力。
- **否掉的方案**：只看 session_id 前缀 —— session 是前端生成的随机串，不含用户信息。

## 4. 实施步骤

1. 后端两个 Service 加 `resolveRate()` 私有校验，`mvn package` 重新打包并重启 8080。
2. `config.py` 增配置项；新建 `auth.py`（验签 + 活跃校验 + 缓存）。
3. `tools.py` 换精确端点、加汇率参数与草稿字段、查上次汇率。
4. `main.py` 收口 CORS / 各路由鉴权 / confirm / audit / debug；`agent.py` 补产物块与提示词。
5. 前端草稿块展示与汇率输入。
6. 写 `scripts/assistant_guard_test.py`，适配既有 3 个助理脚本，跑全量回归与构建。
7. 同步 `docs/落地差距清单.md` §10、PROGRESS、ROADMAP、README、需求基线、SDD 状态、工作区日志。

## 5. 测试策略

| AC | 验证方式 | 覆盖点 |
|---|---|---|
| AC-1 | `assistant_guard_test.py#draft_exact_match` | 草稿 + 落库 DB 双向核对 supplier/currency/item |
| AC-2 / AC-5 | `#rate_required` `#rate_invalid` | 助理与后端两条路径、零落库 |
| AC-3 / AC-4 / AC-6 / AC-7 | `#rate_persist` `#cny_default` `#rate_suggestion` `#rate_override` | 汇率写入、本位币计算、建议值、确认覆盖 |
| AC-8 | `erp_currency_check.py` | 8 项守门、脏单 0 |
| AC-9 / AC-10 | `#forged_token` `#inactive_token` | 篡改签名 / 退出登录 |
| AC-11 / AC-12 | `#draft_owner` `#audit_scope` | 草稿归属、审计范围 |
| AC-13 / AC-14 | `#debug_gate` `#cors_policy` | 调试开关、CORS 预检 |
| AC-15 / AC-16 | 3 个既有助理脚本 + 12 组 ERP 回归 + 构建 | 不破坏基线 |

**回归范围**：采购 e2e、销售 e2e、出库、红冲、两组并发、两组权限、CRUD、双币守门、对账单、调拨、无单收发货；
外加 `vitest`、`vite build`、`mvn package`、`sdd_check.py --all`。后端汇率校验是唯一可能影响旧脚本的改动，
已核实 8 个脚本显式传 CNY+1，走豁免路径。

## 6. 风险

| 风险 | 触发条件 | 应对 |
|---|---|---|
| 助理服务以 Python 3.13 启动 | 误用系统 python | 依赖是 `cp312`，必须用 `C:\Users\zhanghan\.dsh\...\python.exe`（3.12.14）+ `PYTHONPATH=assistant/libs;assistant` |
| 本机 HTTP 代理拦截 127.0.0.1 | 未 unset 代理环境变量 | 所有脚本与服务端统一 `env -u http_proxy -u HTTP_PROXY -u https_proxy -u HTTPS_PROXY -u ALL_PROXY` |
| 中文参数拼 URL | 供应商名称 / reason 直拼 | 用 `urllib.parse.quote` / `urlencode`（M2-05 踩过） |
| 造数单污染基线 | 验收脚本反复跑 | 用例按 remark 前缀 `M2-06验收` 标记并 `cleanup()`；断言用相对基线 |
| 退出登录用例影响共享 token | test 账号被踢 | 用独立账号或重新登录拿新 token，不复用其它回归的 token |

## 7. 工作量估算

| 项 | 预估 | 说明 |
|---|---|---|
| 后端 | 2 个 Service + 重新打包 | 约 30 行校验逻辑 |
| 助理 | 1 个新文件 + 4 个文件改动 | 约 200 行 |
| 前端 | 1 个页面 | 约 30 行模板 + 10 行逻辑 |
| 数据 | 0 | 无 DDL |
| 测试 | 1 个新脚本 + 3 个脚本适配 + 全量回归 | 约 300 行 |
