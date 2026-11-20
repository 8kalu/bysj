# M2-01 供应商对账单 — 规格说明

## 0. 元信息

| 项 | 值 |
|---|---|
| 编号 | M2-01 |
| 状态 | done |
| 所属阶段 | M2 |
| 关联路线图项 | M2-4 供应商对账单 |
| 关联表 | `po_receipt`、`po_receipt_item`、`po_order`、`po_order_item`、`md_supplier` |
| 关联接口 | `GET /erp/statement/supplier`、`POST /erp/statement/export` |
| 创建日期 | 2026-11-10 |

## 1. 背景与问题

月底和供应商结算时，目前只能打开采购订单列表逐张看金额，再用 Excel 手算：
跨币种订单要自己乘汇率、红冲过的单据要自己减掉、草稿单要自己剔除。
这正是 [需求基线.md](../../../需求基线.md) §1 判定「能不能替代 Excel」的最后一环。

实测（2026-11-10）：`po_receipt` 有 14 张已过账、7 张已红冲、9 张草稿；
`po_order` 有 51 张可关联供应商，其中外币单汇率已在 M2-3 收口。数据基础齐备，缺的只是汇总视图。

## 2. 目标

1. 按**供应商 + 自然月**一键得到本期应付金额，本位币口径（`amount_base`）合计可直接用于结算。
2. 明细可追溯到每一张入库单，显示原币金额、币种、汇率、本位币金额。
3. 红冲按「红冲后净额」处理（红冲单不计入应付），跨月红冲扣减原单据所属月，草稿单不参与。
4. 可导出 Excel、可打印，结算时不再打开 Excel 补算。

## 3. 非目标

- 不做付款登记、发票、应付账龄、财务总账（[需求基线.md](../../../需求基线.md) §5 明确排除）。
- 不做客户对账单（销售侧结算单人自用暂不需要）。
- 不做汇率表 / 汇率 API，汇率沿用订单上手工填写的值。
- 不做审批流、不做多人角色定制（D21）。
- 不新增业务表：对账单是**只读聚合视图**，不落库、不产生新单据。

## 4. 场景与用户故事

> 月底，用户打开「供应商对账单」，选 2026-10，选供应商 A，
> 页面给出本期应付 ¥xxx（本位币合计）、按供应商/币种小计、每一张入库单的明细；
> 其中一张 10-31 的单在 11 月被红冲过，明细里仍能看到该单但标注「已红冲」、金额 0，合计自动扣掉这一笔。
> 点「导出 Excel」发给供应商核对，点「打印」留档。全程不打开 Excel 补算。

## 5. 功能需求

| 编号 | 需求 | 优先级 |
|---|---|---|
| FR-1 | 查询参数：月份 `month`（`yyyy-MM`，必填）、供应商 `supplierId`（可空＝全部） | P0 |
| FR-2 | 只统计 `po_receipt.status in ('1','2')`（已过账 / 已红冲）且 `del_flag='0'` 的单据；草稿不参与 | P0 |
| FR-3 | 单据金额（原币）= Σ `po_receipt_item.real_qty × po_order_item.price`；本位币金额 = 原币 × `po_order.exchange_rate` | P0 |
| FR-4 | 红冲单（`status='2'`）**不计入应付**：明细保留可追溯、状态标注「已红冲」、金额置 0，所有汇总跳过该行（[M2-03 spec](../M2-03-单据红冲/spec.md) §12 开放问题「红冲后净额」）。**不取负**：红冲是把同一张单状态 1→2，不是新增负单，取负会双扣 | P0 |
| FR-5 | 汇总：本期本位币应付合计、按供应商小计、按币种小计（原币金额按币种分别列，本位币可跨币种相加） | P0 |
| FR-6 | 明细行含：入库单号、入库日期、供应商、采购订单号、币种、汇率、原币金额、本位币金额、状态、红冲类型、明细行数 | P0 |
| FR-7 | 按 `receipt_date` 所属自然月归期；红冲不改单据日期，故按原月冲减（跨月红冲会改变历史月净额） | P1 |
| FR-8 | `order_id is null` 的无单入库不参与按供应商对账（[M2-03 spec](../M2-03-单据红冲/spec.md) FR-13），实现上用 inner join 天然排除 | P1 |
| FR-9 | 导出 Excel：按当前筛选条件输出本期明细行 | P1 |
| FR-10 | 前端页面：月份/供应商筛选、合计卡片、两张小计表、明细表、导出、打印 | P1 |
| FR-11 | 读接口挂 `erp:statement:list`，导出挂 `erp:statement:export` | P0 |

## 6. 数据变更

无表结构改动、无新增业务表、无新增字段。对账单是只读聚合，全部数据来自既有 5 张表。
唯一的数据变更是**菜单权限数据**：新增 1 个 C 类型菜单 + 2 个 F 类型权限点，
脚本 `data/sql/erp_statement_menu.sql`（幂等，按 menu_id 先删后插）。

## 7. 接口变更

| 方法 | 路径 | 参数 | 返回 |
|---|---|---|---|
| GET | `/erp/statement/supplier` | `month`（必填 `yyyy-MM`）、`supplierId`（可空） | `R<SupplierStatementVo>`：`month`、`lines[]`、`bySupplier[]`、`byCurrency[]`、`totalBase`、`totalDocs`、`totalLines` |
| POST | `/erp/statement/export` | 同上 | Excel 二进制（`StatementLineExportVo` 列） |

`month` 格式非法返回业务异常（不静默当空串查全表）。

## 8. 权限与数据范围

- 沿用 RuoYi `@SaCheckPermission`：`erp:statement:list` / `erp:statement:export`。
- 与看板一致，**不额外加 `@DataPermission`**：单人自用（D21），聚合查询不按部门二次过滤，
  避免对账单与各业务列表口径不一致。菜单只授予管理员角色，不授予 test1/test2 测试角色。
- 导出复用 `ExcelBuilder`，不引入新依赖。

## 9. 验收标准

- **AC-1** 按供应商+自然月查询只返回已过账/已红冲入库单，草稿单不出现｜验证：`scripts/erp_statement_test.py#draft_excluded`
- **AC-2** 明细行含原币金额/币种/汇率/本币金额，且 `amountBase = amount × exchangeRate`｜验证：`scripts/erp_statement_test.py#currency_convert`
- **AC-3** 红冲单据不计入净额：明细可追溯、金额置 0、状态为「已红冲」，合计只扣一次（812→712 而非 612）｜验证：`scripts/erp_statement_test.py#reverse_net`
- **AC-4** 本位币合计等于明细净额之和，按币种小计原币金额正确｜验证：`scripts/erp_statement_test.py#summary`
- **AC-5** 跨月隔离：查 A 月不返回 B 月单据｜验证：`scripts/erp_statement_test.py#month_isolation`
- **AC-6** 供应商筛选生效，只返回该供应商单据｜验证：`scripts/erp_statement_test.py#supplier_filter`
- **AC-7** 无单入库单（order_id 为空）不参与对账｜验证：`scripts/erp_statement_test.py#unordered_excluded`（临时夹具，finally 删除）
- **AC-8** 接口返回金额与数据库直接 SQL 汇总一致｜验证：`scripts/erp_statement_test.py#db_crosscheck`
- **AC-9** 无 `erp:statement:list` 权限的 test 账号返回 403｜验证：`scripts/erp_statement_test.py#permission`
- **AC-10** 导出接口返回合法 xlsx 且包含本期明细｜验证：`scripts/erp_statement_test.py#export`
- **AC-11** 前端生产构建通过且产物含对账单页面｜验证：`pnpm exec vite build --mode production --outDir <独立目录>` + 产物 grep

## 10. 风险与回滚

| 风险 | 影响 | 处理 |
|---|---|---|
| 入库单明细单价 later 被改 | 历史对账单金额漂移 | 单价取 `po_order_item.price`（订单行原值），不取物料当前标准价；订单行不建议改价 |
| 跨月红冲改变历史月净额 | 已发出去的对账单与系统不一致 | 在页面与 spec 明示「按原单据月冲减」；导出的 Excel 带导出时间，重新导出即可 |
| 红冲后明细行仍存在 | 若把红冲单当负单计入，会「+100 → -100」双扣 | 只统计 status 1/2，红冲单金额置 0 且汇总跳过；2026-11-10 实测：取负会得到 612，正确口径为 712 |
| 聚合 SQL 未走索引 | 数据量大后变慢 | `po_receipt` 已有 `idx_po_receipt_status`；按 `receipt_date` 过滤，单人数据量下可接受 |
| 回滚 | 无表结构改动 | 删除 5 个新增 Java/VO 文件 + 前端目录 + 菜单 SQL 记录即可，业务数据零影响 |

## 11. 开放问题

1. 客户（销售）对账单是否要做？→ 暂不做，单人自用先解决采购结算；若后续需要，同一套 SQL 换 `so_shipment` 即可。
2. 是否需要「付款状态」列？→ 不做，[需求基线.md](../../../需求基线.md) §5 已排除财务总账；对账单只负责算清金额。
3. 红冲是否改为按红冲时间归期？→ 当前按原单据月冲减（FR-7），若导师要求「当月体现」，可加 `reverse_time` 口径切换参数。

## 12. 依据

- [需求基线.md](../../../需求基线.md) §1/§5/§10/§11（按本位币汇总、显示原币与汇率、自然月、C1）
- [ROADMAP.md](../../../plans/ROADMAP.md) M2-4（3 轮，月底对账刚需）
- [M2-03 spec](../M2-03-单据红冲/spec.md) FR-13、§12 开放问题（红冲后净额）
- [落地差距清单.md](../../../落地差距清单.md) P0-3
