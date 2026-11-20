# M2-04 无单收发货 — 技术方案

## 1. 方案概述

按设计稿已选的**方案 B（独立接口）**落地：新增两个 `unordered` 建单接口 + 三个 BO，
在两个 `post()` 最前面加「`orderId == null` 时早返回」的无单分支，只走 `InvStockService#change()` 改库存；
红冲完全复用既有 `reverse()`（实测已兼容）。
DDL 只做一件事：把两张明细表的 `order_item_id` 从 NOT NULL 放宽为 NULL，并同步两份建库脚本。
前端在入库/出库列表各加一个「无单」入口与简化弹窗，列表/打印把空订单号显示成「无单」。

## 2. 影响面

| 层 | 文件/对象 | 改动类型 |
|---|---|---|
| 数据库 | `po_receipt_item.order_item_id`、`so_shipment_item.order_item_id` | `MODIFY COLUMN ... NULL`（幂等） |
| 建库脚本 | `data/schema/erp_schema.sql`、`data/schema/so_schema.sql` | 定义同步改可空 + 注释 |
| 线上 SQL | `data/sql/erp_unordered_schema.sql`（新） | 幂等 ALTER，执行两次验 |
| 后端 BO | `UnorderedReceiptBo`、`UnorderedShipmentBo`、`UnorderedDocItemBo`（新） | 新增 |
| 后端 Mapper | `PoReceiptMapper`、`SoShipmentMapper` | 各加 1 个 `selectByIdForUpdate` |
| 后端 Service | `PurchaseReceiptService`、`SalesShipmentService` | 各加 `createUnordered()` + `post()` 开头无单早返回分支；`reverse()` **不改** |
| 后端 Controller | `PurchaseReceiptController`、`SalesShipmentController` | 各加 1 个 `POST /unordered` |
| 后端导出 | `ErpExportMapper.exportReceiptLines` / `exportShipmentLines` | `ifnull(order_no,'无单')` + `statusText` 补 `'2'='已红冲'` |
| 对账单 | `ErpStatementMapper.statementLines` | **不改**（`join po_order` 已排除无单） |
| 前端 API | `api/erp/receipt/index.ts`、`api/erp/shipment/index.ts` | 各加 `addUnorderedReceipt` / `addUnorderedShipment` |
| 前端页面 | `views/erp/receipt/index.vue`、`views/erp/shipment/index.vue` | 按钮 + 弹窗 + 「无单」标签 + 批量粘贴 |
| 前端组件 | `views/erp/components/DocPrint.vue` | `refNo` 为空时显示「无单」 |
| 前端工具 | `utils/erpPaste.ts` | 复用 `parseTransferPaste`（2 列：物料 / 数量），不改 |
| 权限菜单 | `sys_menu` | **不新增**，复用 `erp:receipt:add` / `erp:shipment:add` |
| 定时/异步 | 无 | 无 |

## 3. 关键设计决策

### 决策 1：独立接口，而不是放宽现有 BO

- **选择**：`POST /erp/receipt/unordered`、`POST /erp/shipment/unordered` + 独立 BO + `createUnordered()`。
- **理由**：无单的校验只有「物料存在、数量 > 0、库存够」，与有单的「待收/待发数量、仓库一致、回写订单行、刷新订单状态」是两套语义；
  合并会变成满屏 `if (orderId == null)`，且刚跑绿的有单流程要重测。
- **否掉的方案**：A 放宽现有接口（`@NotNull` 改可空 + 条件校验）、C 单接口加 `bizSource` 分组校验。
- **代价**：多两个端点与三个 BO 类；列表/打印要按 `orderId == null` 做一次展示分流。

### 决策 2：D1 放开明细订单行关联 / D2 不加往来单位列

- **选择**：两张明细表 `order_item_id` 改可空；不新增 `supplier_id` / `customer_id`。
- **理由**：实测线上两张明细表都是 `NOT NULL`，不放开连明细都插不进去；D2 采用设计稿建议的 D2-B——
  无单是低频补录场景，往来单位写备注足够，且需求基线明确无单不参与按订单维度统计。
- **否掉的方案**：D2-A 加列（会连带扩实体、导出、对账单口径，收益极低）。
- **代价**：无单单据做不出「按供应商/客户」统计；这是明确接受的边界。

### 决策 3：`post()` 只加前置早返回分支，原有代码一字不改

- **选择**：`post()` 开头 `selectById` 之后立刻判断 `orderId == null`，是则走新分支并 `return`。
- **理由**：既有 `post()` 第二段 `orderMapper.selectById(null)` 在无单时必然失败；早返回把风险isolate在新分支里，
  有单流程的执行路径与改动前完全一致，11 组既有回归能直接证明没退化。
- **否掉的方案**：把 `post()` 重写成 `if/else` 两大块（diff 大、回归面广）。
- **代价**：方法里多一个分支；但比改一堆条件校验安全。

### 决策 4：无单出库不走 `shipOut()`，只调 `change(-qty)`

- **选择**：无单出库直接 `change(itemId, warehouseId, null, SALE_OUT, bizNo, qty.negate(), operatorId)`。
- **理由**：`shipOut()` = `release()` + `change()`，释放的是销售订单预留的 `locked_qty`；无单没有订单、没有预留，
  调它会把别人的锁定量释放掉。`change()` 自带的 `after >= lockedQty` 能防止吃掉已锁定库存。
- **否掉的方案**：复用 `shipOut()` 并传 0 释放量（语义混乱，且 `release()` 会拒绝 0）。
- **代价**：无单出库不产生 `SALE_RELEASE` 流水，流水页按 `SALE_OUT` 查即可。

### 决策 5：无单分支加单据行锁，有单流程不动

- **选择**：两个单据 Mapper 各加 `selectByIdForUpdate`，**只在无单分支里**加锁重读状态；
  `post()` 开头仍保留带 `@DataPermission` 的 `selectById` 做可见性校验。
- **理由**：M2-05 实测过「无锁 selectById → 并发双扣」，新功能不该自带同样缺陷；
  而直接把开头的 `selectById` 换成 `for update` 会绕掉数据权限拦截（Mapper 里 `selectById` 被 `@DataPermission` 重写）。
- **否掉的方案**：全局替换 `selectById`（引入越权风险）、完全不加锁（新功能自带并发 bug）。
- **代价**：有单流程的并发重复过账隐患仍在，已在 spec §10 明示为遗留，留待单独一轮。

### 决策 6：报表口径

- **选择**：供应商对账单**不改**（`join po_order` 天然排除）；明细导出 `left join` 补 `ifnull(order_no,'无单')`。
- **理由**：实测对账单已排除，改它反而可能引入回归；导出会把无单单据列出来，必须标清来源，
  顺带修 `statusText` 把 `'2'` 从「已过账」改成「已红冲」（既有小 bug）。
- **否掉的方案**：导出也改成 inner join 过滤无单（会丢数据，导出应与列表一致）。

## 4. 实施步骤

1. 写 `data/sql/erp_unordered_schema.sql` 并在 `ry-erp` 执行两次验幂等；同步改两份建库脚本。
2. 新增三个 BO；两个 Mapper 加 `selectByIdForUpdate`。
3. 两个 Service 加 `createUnordered()` + `post()` 无单早返回分支（`reverse()` 不动）。
4. 两个 Controller 加 `/unordered`；`ErpExportMapper` 两处 SQL 微调。
5. `mvn -B package -DskipTests` 打包 → 停旧后端 → 起新 jar → 冒烟两个端点。
6. 前端 API + 两个页面 + `DocPrint`；`vite build` 独立 outDir + `vitest`。
7. 写 `scripts/erp_unordered_test.py`；给 `scripts/erp_reverse_test.py` 补 AC-10 用例。
8. 跑 11 组既有回归 + 双币守门 + 库存对账 + `sdd_check.py --all`。
9. 同步 `落地差距清单.md` / `PROGRESS.md` / `ROADMAP.md` / `README.md` / `需求基线.md` / M2-03 spec+tasks / memory。

## 5. 测试策略

| AC | 验证方式 | 覆盖点 |
|---|---|---|
| AC-1/2 | `erp_unordered_test.py#draft_*` + DB 查主子表 | 草稿不碰库存、字段为 null |
| AC-3/4 | `#validation_reject` + `#item_merge` | 5 类非法入参、同物料合并 |
| AC-5/6 | `#post_*` + `#db_crosscheck` | 库存增减、流水类型与 biz_no、locked 不变、订单表零变化 |
| AC-7 | `#insufficient_rollback` | 超可用量整单回滚 |
| AC-8/9 | `#reverse_*` + `erp_reverse_test.py#ac10_unordered` | 红冲回退、二次红冲拒绝、AC-10 收口 |
| AC-10 | `#stock_reconcile` + `#statement_excluded` | `/erp/stock/check=0`、DB 逐仓对账、对账单排除 |
| AC-11 | `#concurrency` + `#permission` | 恰好 1 次成功、403 |
| AC-12 | `vite build` / `vitest` / 11 组回归 / `sdd_check --all` | 无回归 |

**回归范围**：采购 e2e、销售 e2e、出库、红冲、采购并发、出库并发、权限、入库权限、CRUD、双币守门、供应商对账单、库存调拨（共 12 组）。
因为动了 `post()`，采购/销售/出库/红冲四组是重点；明细导出 SQL 改动由对账单与 CRUD 脚本间接覆盖。

## 6. 风险

| 风险 | 触发条件 | 应对 |
|---|---|---|
| `MODIFY COLUMN` 在已有数据的表上失败 | 存在 `order_item_id` 为 null 之外的约束冲突 | 实测两表均为普通索引列，无外键；执行两次验证 |
| 无单单据被 `test` 账号越权创建 | 权限点复用但 `test` 恰好有 `add` | 验收脚本实测 403；若已有权限则先在 DB 撤销授权（与 M2-03 同法） |
| 后端热更新失败 | 8080 旧 jar 未停 | 先 taskkill 旧 PID，再起新 jar，登录探活后再跑验收 |
| 脚本中文 URL 编码 | 红冲 reason 直接拼 URL | 复用 M2-05 的 `urlencode` 写法 |
| 库存基线被前序回归改变 | 断言写死数值 | 全部用相对断言 + `cleanup_leftovers()`，保证可复跑 |

## 7. 工作量估算

| 项 | 预估 | 说明 |
|---|---|---|
| 后端 | 1 轮 | 3 BO + 2 Mapper 方法 + 2 Service 分支 + 2 Controller 端点 + 2 处导出 SQL |
| 前端 | 0.5 轮 | 2 页面弹窗（复用 `parseTransferPaste`）+ 打印适配 |
| 数据 | 0.1 轮 | 1 个幂等 ALTER 文件 + 2 份建库脚本同步 |
| 测试 | 0.5 轮 | 新验收脚本 + 红冲 AC-10 补例 + 12 组回归 |
