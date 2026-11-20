# M2-05 库存调拨 — 技术方案

## 1. 方案概述

新增两张表 + 一个后端模块（实体 / BO / 导出 VO / Mapper / Service / Controller）+ 一个前端页面与 API，
**完全不改既有采购/销售/入库/出库代码**；过账与红冲各是一个 `@Transactional` 方法，
内部只调用 `InvStockService#change()` 这个唯一库存入口，天然复用行锁、流水与 `after >= locked_qty` 校验。
这样「库存铁律」（`docs/03` §五）不会被绕过，也把回归面压到最小。

## 2. 影响面

| 层 | 文件/对象 | 改动类型 |
|---|---|---|
| 数据库 | `data/sql/erp_transfer_schema.sql`（新） | 新建 `inv_transfer` / `inv_transfer_item`，幂等 DDL |
| 数据库 | `data/sql/erp_transfer_menu.sql`（新） | 菜单 90~96，1 个 C + 6 个 F |
| 后端实体 | `domain/InvTransfer.java`、`domain/InvTransferItem.java`、`domain/bo/TransferSaveBo.java`、`domain/bo/TransferItemBo.java`、`domain/vo/export/TransferLineExportVo.java`（新） | 新增 |
| 后端枚举 | `domain/enums/StockBizType.java` | 新增 1 项 `TRANSFER_REVERSE` |
| 后端 Mapper | `mapper/InvTransferMapper.java`、`mapper/InvTransferItemMapper.java`（新，含导出 SQL） | 新增 |
| 后端 Service | `service/InvTransferService.java`（新）、`service/ErpNoGenerator.java` | 新增 / 加 `transferNo()` |
| 后端接口 | `controller/InvTransferController.java`（新） | 新增 |
| 后端既有代码 | `PurchaseReceiptService` / `SalesShipmentService` / `InvStockService` | **不改动** |
| 前端 API | `src/api/erp/transfer/{types.ts,index.ts}`（新） | 新增 |
| 前端页面 | `src/views/erp/transfer/index.vue`（新） | 新增 |
| 前端工具 | `src/utils/erpPaste.ts` + `src/utils/__tests__/erpPaste.test.ts` | 扩展 `parseTransferPaste`（复用 `toNumber` / 表头识别，不重复造轮子） |
| 前端流水页 | `src/views/erp/stockLog/index.vue` | `BIZ_TYPES` 补 3 项 |
| 权限菜单 | `sys_menu` 90~96 | 新增数据，不授权测试角色 |
| 定时/异步 | 无 | 无 |
| 文档 | `落地差距清单.md` / `PROGRESS.md` / `ROADMAP.md` / `README.md` / `需求基线.md` | 状态与待决项同步 |

## 3. 关键设计决策

### 决策 1：独立调拨单，而不是「入库单 + 出库单」组合

- **选择**：新表 `inv_transfer` / `inv_transfer_item` + 独立 `/erp/transfer` 接口。
- **理由**：组合方案会凭空生成供应商/客户维度金额，污染已完成并通过 20 项验收的 M2-01 供应商对账单；且两仓之间并无真实采购/销售业务。
- **否掉的方案**：复用 `po_receipt` + `so_shipment`（会破坏 `order_id`/`order_item_id` 钩稽）、直接 `inv_stock` 增减（无单据、无流水）。
- **代价**：多两张表、一套 CRUD，但零回归风险。

### 决策 2：过账先出后入、同一事务，复用 `InvStockService#change()`

- **选择**：`post()` 逐行 `change(from, -qty, TRANSFER_OUT)` → `change(to, +qty, TRANSFER_IN)`，全部在单个 `@Transactional` 方法内。
- **理由**：`change()` 内部 `selectForUpdate` 加行锁、写流水、校验 `after >= lockedQty`，已通过 3 组并发用例验证；自己写 SQL 会绕过铁律。
- **否掉的方案**：两条 `update inv_stock set qty=qty±` + 手工 insert 流水（容易漏一条、无锁）。
- **代价**：不同仓库的锁顺序固定为「源仓→目标仓」，双向并发调拨理论上可能死锁，由 MySQL 检测回滚 + 用户重试；单人自用可接受。
- **实施期补充（实测发现）**：仅锁库存行不够，`post()` 最初用无锁 `selectById` 读单据状态，两个并发请求会各自读到「草稿」并双扣。
  已补 `InvTransferMapper#selectByIdForUpdate`，`post()`/`reverse()` 共用同一把单据行锁；
  验收脚本 `#concurrency 同一单据并发过账恰好 1 次成功` 实测通过（codes = 200 + 500）。

### 决策 3：红冲用新增 `TRANSFER_REVERSE` 类型，不复用 TRANSFER_IN/OUT

- **选择**：红冲两笔都记 `TRANSFER_REVERSE`，一正一负，`biz_no` 仍是原调拨单号。
- **理由**：流水页要能按类型区分「正常调拨」与「纠错」；M2-03 已有 `PURCHASE_REVERSE` / `SALE_REVERSE`，风格一致；对账只按 `change_qty` 求和，新增类型不影响 `/erp/stock/check`。
- **否掉的方案**：红冲复用 `TRANSFER_IN`/`TRANSFER_OUT`（无法区分，排查时看不出哪笔是冲正）。
- **代价**：前端 `BIZ_TYPES` 与枚举各加一项。

### 决策 4：不做审批，但前端过账/红冲二次确认

- **选择**：状态机只有 0→1→2，后端无审核接口；前端 `proxy.$modal.confirm` 二次确认。
- **理由**：关闭需求基线 §5 待决项 3；单人自用、审批流被 §5 明确排除；与 M2-03 红冲交互一致。
- **否掉的方案**：加「待审核」状态（多一个状态、多一套权限，无真实复核人）。
- **代价**：误点过账只能红冲，不能撤回到草稿（与现有单据一致）。

### 决策 5：调拨不做金额，批量粘贴复用 `erpPaste.ts`

- **选择**：调拨明细只有「物料 + 数量」，新增 `parseTransferPaste(text, options)` 导出，复用现有 `toNumber` / 表头识别 / 错误整批拒绝；不新建解析器。
- **理由**：调拨不改变资产总额、无单价无汇率；`parsePaste` 要求 3 列（编码/数量/单价），硬套会让用户填一个没意义的 0。
- **否掉的方案**：调拨页直接调 `parsePaste` 并在提示里让用户第三列填 0（体验差）、复制一份解析逻辑（重复开发）。
- **代价**：`erpPaste.ts` 增加一个导出函数 + 4 条单测。

## 4. 实施步骤

1. 落 DDL（`erp_transfer_schema.sql`）+ 菜单 SQL，用 pymysql 执行两次验幂等、查 90~96 空闲。
2. 后端：实体 / BO / 导出 VO / 枚举 / 两个 Mapper / `ErpNoGenerator#transferNo()` / `InvTransferService` / `InvTransferController`。
3. `mvnw -B package -DskipTests` 打包，启动 Redis + 后端（8080，`--api-decrypt.enabled=false --captcha.enable=false`）。
4. 编写 `scripts/erp_transfer_test.py`（真实 API + DB 交叉验证 + 权限 + 并发 + 导出），先跑通 AC-1~9。
5. 前端：`parseTransferPaste` + 单测、API、页面、流水页筛选项，`vitest` + 独立 `outDir` 构建。
6. 跑 9 组既有回归 + 双币守门 + `sdd_check --all`，修任何 FAIL。
7. 更新台账 / PROGRESS / ROADMAP / README / 需求基线待决项，spec 标 `done`、tasks 全勾。

## 5. 测试策略

| AC | 验证方式 | 覆盖点 |
|---|---|---|
| AC-1 / AC-2 | 真实 API 建单 + DB 查表 | 草稿不动库存、5 类非法入参 |
| AC-3 / AC-6 / AC-7 | 过账/红冲前后 DB 快照对比 + `inv_stock_log` 类型与 `change_qty` 汇总 | 一进一出、红冲回退、对账恒 0 |
| AC-4 / AC-5 | 重复调用 + 库存不足用例，比对前后余额与流水行数 | 幂等、事务回滚 |
| AC-8 / AC-9 | `test` / `admin` 双账号 + 导出字节 zipfile 解析 | 权限、xlsx 合法性 |
| AC-10 | Python 线程池并发 POST 过账 | 行锁、无负库存 |
| AC-11 | vitest + vite build 产物 grep | 前端可交付 |
| AC-12 | 9 组既有回归 + `sdd_check --all` | 防回归 |

**回归范围**：采购 e2e（15）、销售 e2e（13）、出库（17）、红冲（28/30）、并发（6）、出库并发（6）、权限（8）、入库权限（3）、CRUD（6）、双币守门（8）。
新增表与接口不改既有代码，理论上零影响；仍全跑一遍，防止 MyBatis 扫描/菜单数据等隐性冲突。

## 6. 风险

| 风险 | 触发条件 | 应对 |
|---|---|---|
| `mvnw package` 编译失败（`@Slf4j` / 常量名 / `@Select` 占位符） | 新增 Java 文件 | 先 `compile` 再打包；`@Select` 一律用 `#{}` |
| 菜单 ID 与已有冲突导致白屏 | 90~96 已被占用 | 执行前 DB 查询确认空闲；`is_frame='N'`、`is_cache='Y'`、一级目录 path 不带 `/` |
| 本机 HTTP 代理拦截 127.0.0.1 | 跑 Python 验收脚本 | 运行前 unset `http_proxy/HTTPS_PROXY/ALL_PROXY` 等 |
| `SERVER__PORT` 覆盖启动端口 | 环境变量残留 | `unset SERVER__PORT` + `--server.port=8080` |
| 测试遗留单据/流水污染后续回归 | 脚本失败中断 | `finally` 清理夹具；用正规采购入库补货而非直接改库 |

## 7. 工作量估算

| 项 | 预估 | 说明 |
|---|---|---|
| 数据 | 0.3 轮 | 2 张表 + 7 条菜单 |
| 后端 | 1.2 轮 | 10 个 Java 文件 + 打包重启 |
| 前端 | 0.8 轮 | 3 个新文件 + 2 处扩展 + 构建 |
| 测试 | 0.7 轮 | 新验收脚本 + 单测 + 全量回归 |
| 合计 | 约 3 轮 | 与 ROADMAP M2-5「3 轮」一致 |
