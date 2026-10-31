# M2-03 单据红冲 — 技术方案

## 1. 方案概述

在 `PurchaseReceiptService` 和 `SalesShipmentService` 各加一个 `reverse(id, reason)` 事务方法：
锁单据 → 校验状态 → 按原明细分两路处理（入库减少库存 / 出库增加库存）→ 回退订单行数量 →
刷新订单状态 → 原单置 `status='2'`。库存变动全部通过 `InvStockService` 走标准流水，
不直接改 `inv_stock`，保证 `/erp/stock/check` 恒为 0。

## 2. 影响面

| 层 | 文件/对象 | 改动类型 |
|---|---|---|
| 数据库 | `po_receipt`、`so_shipment` | 各加 3 列（reverse_time/by/reason） |
| 数据库 | `inv_stock_log.biz_type` | 枚举加 2 个值，无 DDL |
| 数据库 | `inv_stock_log.unit_cost` / `amount` | **成本预留**：新增 2 列（可空） |
| 后端枚举 | `StockBizType` | 增加 `PURCHASE_REVERSE`、`SALE_REVERSE` |
| 后端实体 | `PoReceipt`、`SoShipment` | 增加 3 个字段 |
| 后端 Service | `InvStockService` | 新增 `reverseIn` / `reverseOut`（或复用 change，带负号） |
| 后端 Service | `PurchaseReceiptService`、`SalesShipmentService` | 新增 `reverse` |
| 后端 Service | `PoOrderService`/`SalesOrderService` | 复用已有 `refreshStatus` |
| 后端 Mapper | `PoReceiptMapper`、`SoShipmentMapper` | 新增 `selectByIdForUpdate` |
| 后端接口 | `PurchaseReceiptController`、`SalesShipmentController` | 新增 `POST /reverse/{id}` |
| 前端页面 | `views/erp/receipt/index.vue`、`shipment/index.vue` | 状态枚举 + 红冲按钮 + 原因弹窗 |
| 权限菜单 | `sys_menu` | 新增 2 个按钮权限 |
| 定时/异步 | 无 | - |

## 3. 关键设计决策

### 决策 1：反向流水，而不是红字单据

- **选择**：原单置 `status='2'`，写一条反向 `inv_stock_log`，不新建负数量单据。
- **理由**：
  1. 库存流水本身是事件流，反向事件天然可表达，无需为负数改造所有统计。
  2. 报表口径不变（已红冲单据不计入已入库），不需要在每处 `sum` 里加 `status<>'2'`。
  3. 单据数量字段保持正数，避免"负数量"在打印/导出里造成困惑。
- **否掉的方案**：生成红字单据（会计上更规范）。代价是所有汇总查询要改为"正负相加"，
  且打印版式要支持负数，v1 不值得。
- **代价**：原单状态被改写，历史状态不可回溯（但 `reverse_time` 等字段保留了痕迹）。

### 决策 2：整单红冲，不支持按行

- **选择**：只能整张单据红冲。
- **理由**：按行红冲要把「部分红冲」的状态、剩余可红冲数量、重复红冲组合全部建模，
  复杂度是整单的 3 倍以上，而实际场景里开错单基本都是整单开错。
- **代价**：部分行错误时，只能整单红冲后重开。

### 决策 3：出库红冲不自动重新锁定

- **选择**：红冲出库单只加回库存，`locked_qty` 不动，也不改订单的锁定。
- **理由**：订单可能已关闭或交期已过，自动锁定会制造"看不见的占用量"。
  重新发货应该走「订单重新审核」这一显式动作。
- **代价**：用户需要理解"货回来了，但订单可用量没回来"，靠前端提示说明。

### 决策 4：入库红冲前校验可用量

- **选择**：若 `qty - locked_qty - reverseQty < 0` 则整单拒绝。
- **理由**：库存被其他订单锁定后，盲目扣减会让可用量变负，后续出库全部异常。
- **代价**：用户要先解除锁定（关闭订单或红冲对应出库单）才能红冲。

## 4. 实施步骤

1. DDL：两张表各加 3 列（幂等脚本，参考 `alter_master_address.sql` 的存储过程写法）
2. `StockBizType` 增加两个枚举值
3. 实体 `PoReceipt` / `SoShipment` 增加字段
4. `InvStockService` 增加：入库红冲（带负数量的 change + 可用量校验）、出库红冲（正数量 change）
5. `PurchaseReceiptService.reverse` / `SalesShipmentService.reverse`
6. 两个 Controller 加接口 + 权限点
7. 菜单 SQL：两个按钮权限
8. 前端：状态映射加 `2=已红冲`、红冲按钮、原因弹窗
9. 写 `scripts/erp_reverse_test.py`
10. 回归四组脚本

## 5. 测试策略

| AC | 验证方式 | 覆盖点 |
|---|---|---|
| AC-1 | `erp_reverse_test.py#receipt_reverse_stock` | 库存精确回退 |
| AC-2 | `#receipt_reverse_order` | 订单行与状态回退 |
| AC-3 | `#receipt_reverse_twice` | 幂等 |
| AC-4 | `#receipt_reverse_draft` | 状态机 |
| AC-5 | `#receipt_reverse_negative` | 可用量校验 |
| AC-6 | `#shipment_reverse_stock` | 出库红冲与锁定不变 |
| AC-7 | `#reverse_log` | 流水类型与单号 |
| AC-8 | `erp_permission_test.py#reverse_forbidden` | 权限 |
| AC-9 | `#check_after_reverse` | 账实一致 |

**回归范围**：采购 e2e、销售 e2e、权限、并发四组脚本全跑；重点看 `stock/check` 是否仍为 0。

## 6. 风险

| 风险 | 触发条件 | 应对 |
|---|---|---|
| 并发双红冲 | 两个请求同时点 | 事务内 `selectByIdForUpdate` 锁单据，状态校验放在锁之后 |
| 红冲后报表口径争议 | 对账单统计时 | 在 spec 开放问题里固定"红冲后净额"，写进对账单需求 |
| 前端状态枚举遗漏 | 只改了列表没改打印 | 打印的 `R_STATUS` 同步加 `2=已红冲` |

## 7. 工作量估算

| 项 | 预估 | 说明 |
|---|---|---|
| 数据 | 0.5 轮 | DDL + 枚举 |
| 后端 | 2 轮 | 两个 Service + 校验 |
| 前端 | 1 轮 | 两个页面状态与按钮 |
| 测试 | 1 轮 | 9 条 AC 的脚本 |
| 合计 | 4–5 轮 | 含回归 |
