# M2-03 单据红冲 — 规格说明

## 0. 元信息

| 项 | 值 |
|---|---|
| 编号 | M2-03 |
| 状态 | done |
| 所属阶段 | M2 |
| 关联路线图项 | M2-3 单据红冲 |
| 关联表 | `po_receipt`、`po_receipt_item`、`so_shipment`、`so_shipment_item`、`inv_stock`、`inv_stock_log`、`po_order`、`so_order` |
| 关联接口 | `POST /erp/receipt/reverse/{id}`、`POST /erp/shipment/reverse/{id}` |
| 创建日期 | 2026-10-31 |

## 1. 背景与问题

现在单据一旦过账，就**没有任何合法途径撤销**：

- 开错单、数量填错、仓库选错，只能直接改数据库
- 改库不会产生库存流水，`inv_stock` 与 `inv_stock_log` 的汇总会对不上，`/erp/stock/check` 立刻不为 0
- 订单行的 `received_qty` / `shipped_qty` 无法回退，订单永远卡在"部分入库/部分出库"

这已经影响到日常使用：测试数据写错只能手工清理，越往后数据越多越难清。

## 2. 目标

1. 已过账的**采购入库单**和**销售出库单**可以被红冲，库存回退且流水可追溯。
2. 红冲后订单行数量与订单状态自动回退，无需手工修数据。
3. 红冲是一次不可逆的显式操作，单据上永久留痕（谁、何时、为什么）。

## 3. 非目标

1. **不做部分红冲**：v1 只能整单红冲，不支持"红冲其中两行"。
2. **不做红冲的红冲**：不允许对已红冲单据再次操作，需要恢复请重新开单。
3. **不做审批流**：红冲填原因即可，不引入多级审批。
4. 不做删除单据：红冲替代删除，原单始终保留。
5. 不改动历史统计口径：红冲后原单不再计入"已入库"，报表按现有规则自然变化。

## 4. 场景与用户故事

- 作为仓管，我把 100 件入库错录成 1000 件，过账后才发现，希望红冲这张入库单，让库存回到入库前。
- 作为销售，我给客户发错货并过账，希望红冲出库单，把货退回库存。
- 作为管理者，我要能看到某张单"已红冲"，以及是谁在什么时候、因为什么红冲的。
- 异常场景：有人试图对草稿单红冲、对已红冲的单再红冲、或红冲后库存会变负数——这些都必须被明确拒绝并给出原因。

## 5. 功能需求（FR）

| 编号 | 需求 | 优先级 |
|---|---|---|
| FR-1 | 仅 `status='1'`（已过账）的入库单/出库单允许红冲，其余状态（0 草稿、2 已红冲）拒绝 | P0 |
| FR-2 | 红冲必须填写原因，长度 2–255；原因为空拒绝 | P0 |
| FR-3 | 红冲在**同一事务**内完成：写反向库存流水 → 回退订单行数量 → 刷新订单状态 → 原单置 `status='2'` 并记录红冲人/时间/原因 | P0 |
| FR-4 | 入库单红冲：`inv_stock.qty` 减少，若减少后 `qty - locked_qty < 0` 则拒绝整单红冲 | P0 |
| FR-5 | 出库单红冲：`inv_stock.qty` 增加，**锁定保持不变**（不自动重新占用库存） | P0 |
| FR-6 | 红冲后订单行 `received_qty` / `shipped_qty` 扣减对应数量，不得小于 0 | P0 |
| FR-7 | 红冲后刷新订单状态：全部入库/发货 → 部分；部分 → 已审核；若无任何已收/已发则回到已审核 | P0 |
| FR-8 | 反向流水 `biz_type` 分别为 `PURCHASE_REVERSE` / `SALE_REVERSE`，`biz_no` 沿用原单号，`remark` 记录红冲原因 | P1 |
| FR-9 | 接口挂数据权限，无权用户看不到的单据也不能红冲 | P0 |
| FR-10 | 前端单据列表增加「已红冲」状态展示与红冲入口，二次确认并要求填写原因 | P1 |
| FR-11 | 红冲必须选择**原因分类**：`纠正错误` / `客户退货`，另填说明文本 | P0 |
| FR-12 | 入库单/出库单的订单关联**允许为空**（无单收发货）；无单单据红冲只回退库存，不回写订单。实现方式见 [M2-04 规格](../M2-04-无单收发货/spec.md)：独立接口 + `post()` 无单分支（2026-11-11 已落地） | P0 |
| FR-13 | 无单单据在列表与打印件标注「无单」，不参与按订单维度统计 | P1 |

## 6. 数据变更

| 表 | 变更 | 字段 | 类型 | 可空 | 默认值 | 说明 |
|---|---|---|---|---|---|---|
| `po_receipt` | 新增列 | `reverse_time` | datetime | 是 | NULL | 红冲时间 |
| `po_receipt` | 新增列 | `reverse_by` | bigint | 是 | NULL | 红冲人 |
| `po_receipt` | 新增列 | `reverse_reason` | varchar(255) | 是 | NULL | 红冲原因 |
| `so_shipment` | 新增列 | `reverse_time` | datetime | 是 | NULL | 红冲时间 |
| `so_shipment` | 新增列 | `reverse_by` | bigint | 是 | NULL | 红冲人 |
| `so_shipment` | 新增列 | `reverse_reason` | varchar(255) | 是 | NULL | 红冲原因 |
| `po_receipt` | 新增列 | `reverse_type` | varchar(16) | 是 | NULL | `MISTAKE` 纠正错误 / `RETURN` 客户退货 |
| `so_shipment` | 新增列 | `reverse_type` | varchar(16) | 是 | NULL | 同上 |
| `po_receipt` | 放宽约束 | `order_id` | bigint | 是 | NULL | 支持无单入库 |
| `so_shipment` | 放宽约束 | `order_id` | bigint | 是 | NULL | 支持无单出库 |
| `inv_stock_log` | 新增列 | `unit_cost` / `amount` | decimal(18,6) / decimal(18,2) | 是 | NULL | 成本预留（D22） |
| `inv_stock_log` | 枚举扩展 | `biz_type` | varchar(32) | 否 | - | 增加 `PURCHASE_REVERSE`、`SALE_REVERSE` |

**兼容性**：不新增状态值时，`status='2'` 复用（原含义只有 0/1）。历史数据无需回填，`reverse_*` 全部为 NULL 即表示未红冲。

## 7. 接口变更

| 方法 | 路径 | 权限点 | 入参 | 出参 | 说明 |
|---|---|---|---|---|---|
| POST | `/erp/receipt/reverse/{id}` | `erp:receipt:reverse` | `reason`(body/param, 必填) | `R<Void>` | 红冲入库单 |
| POST | `/erp/shipment/reverse/{id}` | `erp:shipment:reverse` | `reason`(body/param, 必填) | `R<Void>` | 红冲出库单 |

列表接口 `status` 参数新增可选值 `2`。

## 8. 权限与数据范围

- 红冲属于高危操作，单独权限点：`erp:receipt:reverse`、`erp:shipment:reverse`，默认只给管理员和仓库主管。
- 数据范围沿用单据本身的 `@DataPermission`（`create_dept` / `create_by`）：**看不到的单据不能红冲**，Service 内先做一次可见性校验再操作。
- 红冲操作写入 `sys_oper_log`（`@Log(businessType = UPDATE)`）。

## 9. 验收标准（AC）

- **AC-1** 对已过账入库单红冲后，`inv_stock.qty` 精确回到入库前数值（误差 0）｜验证：scripts/erp_reverse_test.py#receipt_reverse_stock
- **AC-2** 红冲后订单行 `received_qty` 减回，订单状态由 3（全部入库）变为 2（部分入库）｜验证：scripts/erp_reverse_test.py#receipt_reverse_order
- **AC-3** 同一张入库单第二次红冲被拒绝，提示"已红冲"｜验证：scripts/erp_reverse_test.py#receipt_reverse_twice
- **AC-4** 草稿状态（`status='0'`）的入库单红冲被拒绝｜验证：scripts/erp_reverse_test.py#receipt_reverse_draft
- **AC-5** 红冲会导致可用量为负时整单拒绝，库存无变化｜验证：scripts/erp_reverse_test.py#receipt_reverse_negative
- **AC-6** 出库单红冲后 `inv_stock.qty` 增加相应数量，`locked_qty` 保持不变｜验证：scripts/erp_reverse_test.py#shipment_reverse_stock
- **AC-7** 红冲产生一条 `biz_type='PURCHASE_REVERSE'` 的流水，`biz_no` 等于原入库单号｜验证：scripts/erp_reverse_test.py#reverse_log
- **AC-8** 无 `erp:receipt:reverse` 权限的账号调用红冲接口返回 403｜验证：scripts/erp_permission_test.py#reverse_forbidden
- **AC-9** 红冲后 `/erp/stock/check` 仍返回 0（流水与余额一致）｜验证：scripts/erp_reverse_test.py#check_after_reverse
- **AC-10** 无单入库单可正常过账，红冲后库存回退且不影响任何订单字段｜验证：scripts/erp_reverse_test.py#AC-10（2026-11-11 M2-04 实施后补测）+ scripts/erp_unordered_test.py#reverse_receipt
- **AC-11** 红冲时选择「客户退货」与「纠正错误」，落库的 `reverse_type` 分别为 `RETURN` / `MISTAKE`｜验证：scripts/erp_reverse_test.py#reverse_type
- **AC-12** 未选择原因分类时红冲被拒绝｜验证：scripts/erp_reverse_test.py#reverse_type_required

## 10. 风险与回滚

| 风险 | 影响 | 应对 |
|---|---|---|
| 红冲入库单导致库存为负 | 账实不符 | FR-4 前置校验，整单拒绝而不是部分执行 |
| 并发重复红冲 | 库存被回退两次 | 事务内 `selectByIdForUpdate` 锁单据，状态校验后置为 '2' |
| 红冲出库单后忘记重新锁定 | 订单可发数量虚高 | 明确写进非目标/FR-5：不自动锁定，由业务重新审核 |
| 误操作红冲正常单据 | 数据回退 | 前端二次确认 + 必填原因 + 操作日志 |

**回滚方案**：
- 代码层：接口下线即可，`status='2'` 的单据保持只读。
- 数据层：红冲不可自动撤销；如确认误红冲，由 DBA 按 `inv_stock_log` 反向补一张人工单据（需记录在案）。

## 11. 开放问题

1. 红冲是否允许跨月？（影响对账单口径）→ 建议允许，但对账单按"红冲后净额"统计。
2. 是否需要红冲凭证号（`reverse_no`）？→ v1 先用原单号 + `REVERSE` 类型区分。
3. 出库单红冲后，订单是否需要自动回到"已审核"以便重新发货？→ 按 FR-7 刷新状态即可，重新审核由人操作。
