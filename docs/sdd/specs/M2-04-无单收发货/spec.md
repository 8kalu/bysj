# M2-04 无单收发货 — 规格说明

## 0. 元信息

| 项 | 值 |
|---|---|
| 编号 | M2-04 |
| 状态 | done |
| 所属阶段 | M2 |
| 关联路线图项 | `docs/落地差距清单.md` P0-5；`docs/design/M2-04-无单收发货.md`（方案 B 已选） |
| 关联表 | `po_receipt`、`po_receipt_item`、`so_shipment`、`so_shipment_item`；读写 `inv_stock`、`inv_stock_log`；只读 `md_item`、`md_warehouse` |
| 关联接口 | 新增 `POST /erp/receipt/unordered`、`POST /erp/shipment/unordered`；既有 `post/{id}`、`reverse/{id}` 内部分支 |
| 创建日期 | 2026-11-11 |

## 1. 背景与问题

**实测结果（2026-11-11，读代码 + 查线上库，不凭设计稿记忆）**：

| 检查 | 结果 |
|---|---|
| 主表 `order_id` | `po_receipt.order_id` / `so_shipment.order_id` **已可空**（`information_schema.is_nullable=YES`） |
| 明细表 `order_item_id` | 两张明细表 **NOT NULL**（`erp_schema.sql:225`、`so_schema.sql:155`），线上库同样 `NO` → 无单明细存不进去 |
| BO 校验 | `ReceiptSaveBo.orderId` / `SoShipmentSaveBo.orderId` / 两个 ItemBo 的 `orderItemId` 全是 `@NotNull` |
| `create()` | `PurchaseReceiptService.java:63`、`SalesShipmentService.java:66` 第一行就 `selectById(orderId)`，无单不可用 |
| `post()` | `PurchaseReceiptService.java:112` 用 `selectById(receipt.getOrderId())` 后再锁订单；`SalesShipmentService.java:126` 同构 → **orderId 为 null 会直接失败** |
| `reverse()` | 两个 Service 的红冲方法**已有** `orderId != null` / `orderItemId != null` 分支，只回退库存、不回写订单 → **已兼容，本轮不改** |
| 对账单 | `ErpStatementMapper.statementLines` 用 `join po_order`，天然排除无单入库（FR-10 无需改） |
| 明细导出 | `ErpExportMapper.exportReceiptLines` / `exportShipmentLines` 用 `left join` 订单 → 无单单会导出，但订单号为空、状态 `2` 被错误显示成「已过账」 |
| 全仓 grep | `unordered` / `createUnordered` / 无单接口 → **0 命中**；`scripts/erp_reverse_test.py:8` 明确把 AC-10 挂在本需求下 |

**问题**：需求基线 §8 要求「出入库均可无单」（临时补货、样品、补发、报损），
但当前只能靠伪造采购/销售订单来挪库存，既污染订单数量与供应商对账单金额，又让红冲 AC-10 一直挂空。
设计稿 D1/D2 一直标「待确认」，本 spec 在 §11 定案后关闭。

## 2. 目标

1. 能开出**无单入库单**与**无单出库单**（仓库 / 日期 / 备注 / 多行物料），草稿不动库存，过账后库存按数量精确增减并留下 `PURCHASE_IN` / `SALE_OUT` 流水。
2. 无单单能走**既有红冲**：库存精确回退，订单表零变化（收口 M2-03 AC-10，使其 spec 可标 done）。
3. 有单流程零回归；无单单据在列表/明细/打印/导出标「无单」，且不进入供应商对账单。

## 3. 非目标

- **不改**既有按单接口 `POST /erp/receipt`、`POST /erp/shipment` 的入参与校验（方案 B，避免回归已绿链路）。
- 不新增 `supplier_id` / `customer_id` 列（D2-B，往来单位只写备注）。
- 不做无单单据的编辑、物理删除、审批流；纠错走「红冲后重开」。
- 不做无单出库的库存预占/锁定释放（无单没有订单可锁），也不参与按订单维度统计。
- 不做客户（销售）对账单、成本重算、批次效期、汇率/金额字段。
- 不新增菜单权限记录：无单接口复用 `erp:receipt:add` / `erp:shipment:add`，避免菜单膨胀。
- 不做 Excel 文件导入（D19）；明细录入支持手工选物料 + 文本批量粘贴。

## 4. 场景与用户故事

**主流程**：作为单人使用者，我收到一批没有采购订单的样品，希望直接在入库单页点「无单入库」，
选仓库、粘贴两行物料数量、保存草稿后过账；以便库存和流水立刻对上，不必先伪造一张采购订单。

**异常流程 1**：作为使用者，我在无单出库弹窗里把数量填成 0、选了不存在的物料、或出库量超过可用库存，
希望系统整单拒绝且库存与流水零变化，而不是扣成负数或吃掉销售订单已锁定的量。

**异常流程 2**：作为使用者，我发现无单入库数量录错，希望红冲该单让库存回到过账前，
并且采购订单的已收数量、订单状态**完全不受影响**。

## 5. 功能需求（FR）

| 编号 | 需求 | 优先级 |
|---|---|---|
| FR-1 | DDL 把 `po_receipt_item.order_item_id`、`so_shipment_item.order_item_id` 改为可空；建库脚本 `erp_schema.sql` / `so_schema.sql` 同步；SQL 幂等可重复执行 | P0 |
| FR-2 | 新增独立 BO：`UnorderedReceiptBo` / `UnorderedShipmentBo` / `UnorderedDocItemBo`（仓库、日期、整单备注、明细 `itemId`+`qty`；明细表无 remark 列，不扩表） | P0 |
| FR-3 | 建单校验：仓库存在、日期必填、明细非空、每行 `qty > 0`、物料存在；同一物料多行合并数量；校验失败不落任何数据 | P0 |
| FR-4 | 建单生成唯一单号（复用 `ErpNoGenerator#receiptNo()` / `shipmentNo()`），主表 `order_id = null`、明细 `order_item_id = null`、`should_qty = real_qty = qty`、状态 `0` 草稿 | P0 |
| FR-5 | `post()` 方法最前面加无单早返回分支（`orderId == null`）：逐行走 `InvStockService#change()`，入库 `+qty` / 出库 `-qty`，置 `status='1'` + `post_time`；**原有按单代码零改动** | P0 |
| FR-6 | 无单出库**不调用** `shipOut()`（不释放锁定），直接 `change(-qty)`；由 `change()` 的 `after >= lockedQty` 保证已锁定量不被吃掉 | P0 |
| FR-7 | 无单分支过账加单据行锁（新增 `selectByIdForUpdate`），并发重复过账恰好 1 次成功；`selectById`（带数据权限）仍保留在最前做可见性校验 | P0 |
| FR-8 | 红冲沿用既有 `reverse()` 无单分支：只回退库存、不回写订单、不刷新订单状态；反向流水 `PURCHASE_REVERSE` / `SALE_REVERSE` | P0 |
| FR-9 | 列表/明细/打印把 `orderId == null` 显示为「无单」灰色标签，不显示空白或数字 id | P1 |
| FR-10 | 供应商对账单继续按 `join po_order` 排除无单；明细导出 `left join` 补 `ifnull(order_no,'无单')`，并修 `statusText` 对 `'2'` 显示「已红冲」 | P1 |
| FR-11 | 前端入库/出库列表各加「无单入库 / 无单出库」按钮与简化弹窗（仓库、日期、备注、明细批量粘贴），过账/红冲沿用既有按钮 | P1 |
| FR-12 | 无单接口复用 `erp:receipt:add` / `erp:shipment:add`，无权限账号返回 403 | P0 |

## 6. 数据变更

| 表 | 变更 | 字段 | 类型 | 可空 | 默认值 | 说明 |
|---|---|---|---|---|---|---|
| `po_receipt_item` | 放宽约束 | `order_item_id` | bigint(20) | **是** | null | 无单入库明细没有订单行；有单数据仍写入，不改语义 |
| `so_shipment_item` | 放宽约束 | `order_item_id` | bigint(20) | **是** | null | 同上 |
| `po_receipt` / `so_shipment` | 无 DDL 变更 | `order_id` | bigint | 是 | null | 实测已可空，仅写入 null |
| `data/schema/erp_schema.sql` | 建库脚本同步 | `order_item_id` | — | 是 | null | 防止新机器重建又变回 NOT NULL |
| `data/schema/so_schema.sql` | 建库脚本同步 | `order_item_id` | — | 是 | null | 同上 |
| `inv_stock` / `inv_stock_log` | 无结构变更 | — | — | — | — | 只写新流水行，类型沿用既有枚举 |

**兼容性**：`MODIFY COLUMN ... NULL` 是幂等放宽约束，已有行数据不变；不新增表、不新增列、不新增菜单记录；
无单单据不加供应商/客户列（D2-B）。SQL 落库文件 `data/sql/erp_unordered_schema.sql`。

## 7. 接口变更

| 方法 | 路径 | 权限点 | 入参 | 出参 | 说明 |
|---|---|---|---|---|---|
| POST | `/erp/receipt/unordered` | `erp:receipt:add` | `UnorderedReceiptBo` | `R<Long>` | 无单入库草稿 |
| POST | `/erp/shipment/unordered` | `erp:shipment:add` | `UnorderedShipmentBo` | `R<Long>` | 无单出库草稿 |
| POST | `/erp/receipt/post/{id}` | 不变 | 路径 id | `R<Void>` | 内部按 `orderId` 分流，无单走新分支 |
| POST | `/erp/shipment/post/{id}` | 不变 | 路径 id | `R<Void>` | 同上 |
| POST | `/erp/receipt/reverse/{id}` | 不变 | 路径 id + `reason` + `reverseType` | `R<Void>` | 已兼容，不改 |
| POST | `/erp/shipment/reverse/{id}` | 不变 | 同上 | `R<Void>` | 已兼容，不改 |

`UnorderedReceiptBo`：`warehouseId`、`receiptDate` 必填；`items` 至少一行，每行 `itemId` 必填、`qty > 0`。
`UnorderedShipmentBo`：`warehouseId`、`shipmentDate` 必填，其余同上。
校验失败返回业务异常（`code != 200`），不落任何数据。

## 8. 权限与数据范围

- 复用既有 `@SaCheckPermission("erp:receipt:add")` / `erp:shipment:add`，**不新增菜单/权限点**。
- `post()` 仍以 `receiptMapper.selectById()`（带 `@DataPermission(create_dept/create_by)`）开头做可见性校验；
  无单分支内新增的 `selectByIdForUpdate` 只是加锁重读，**不替代**数据权限校验。
- 无单单据同样写 `create_dept` / `create_by`（继承 `BaseEntity`），列表沿用既有行级过滤。
- 单人自用（D21），不引入角色定制。
- **实测（2026-11-11）**：`test` / `test1` 账号原本已被授予这两个 add 权限点，直接调用会到达业务校验而不是 403。
  验收脚本为不改既有授权、不破坏回归，临时撤销 `test` 在 `sys_role_menu` 的两条授权 → 验证真 403 →
  `finally` 恢复（实测恢复 2/2）；未登录请求返回 401。

## 9. 验收标准（AC）

- **AC-1** 建无单入库草稿成功，主表 `order_id is null`、明细 `order_item_id is null` 且 `should_qty = real_qty`，库存/流水/`locked_qty` 零变化｜验证：`scripts/erp_unordered_test.py#draft_receipt`
- **AC-2** 建无单出库草稿成功，字段同上；列表可查到并标「无单」｜验证：`scripts/erp_unordered_test.py#draft_shipment` + `#list_label`
- **AC-3** 五类非法入参（仓库不存在 / 明细为空 / 数量 ≤ 0 / 物料不存在 / 日期为空）全被拒且不落数据｜验证：`scripts/erp_unordered_test.py#validation_reject`
- **AC-4** 同一物料多行自动合并数量，草稿明细行数正确｜验证：`scripts/erp_unordered_test.py#item_merge`
- **AC-5** 无单入库过账后库存精确 `+qty`，新增 `PURCHASE_IN` 流水且 `biz_no` = 入库单号；订单表零变化｜验证：`scripts/erp_unordered_test.py#post_receipt` + `#db_crosscheck`
- **AC-6** 无单出库过账后库存精确 `-qty`，新增 `SALE_OUT` 流水，`locked_qty` 不变（不走 `shipOut`）｜验证：`scripts/erp_unordered_test.py#post_shipment` + `#db_crosscheck`
- **AC-7** 无单出库数量超过可用量（含已锁定量）时整单拒绝，库存与流水零变化｜验证：`scripts/erp_unordered_test.py#insufficient_rollback`
- **AC-8** 无单入库红冲后库存精确回退、`PURCHASE_REVERSE` 流水正确，且采购订单 `received_qty`/状态前后完全一致（M2-03 AC-10）｜验证：`scripts/erp_unordered_test.py#reverse_receipt` + `scripts/erp_reverse_test.py#ac10_unordered`
- **AC-9** 无单出库红冲后库存精确加回、`SALE_REVERSE` 流水正确、`locked_qty` 不变；二次红冲被拒｜验证：`scripts/erp_unordered_test.py#reverse_shipment` + `#idempotent`
- **AC-10** 全流程结束 `/erp/stock/check = 0`，DB 逐仓 `sum(change_qty) = qty` mismatch=0；无单单据不出现在供应商对账单｜验证：`scripts/erp_unordered_test.py#stock_reconcile` + `#statement_excluded`
- **AC-11** 同一无单单并发过账恰好 1 次成功；无权限账号访问两个 unordered 接口返回 403｜验证：`scripts/erp_unordered_test.py#concurrency` + `#permission`
- **AC-12** 前端生产构建通过且产物含「无单入库/无单出库」；既有 11 组回归 + 双币守门零 FAIL；`sdd_check.py --all` 全 PASS｜验证：`pnpm exec vite build --mode production --outDir <独立目录>` + 回归输出 + `python scripts/sdd_check.py --all`

## 10. 风险与回滚

| 风险 | 影响 | 应对 |
|---|---|---|
| `post()` 加分支改到已验证代码 | 有单流程回归 | 分支放在方法最前并早返回，原有代码一字不改；AC-12 跑 11 组既有回归 |
| 明细 `order_item_id` 放开可空 | 有单钩稽逻辑误读 null | 有单建单仍写入 id；红冲已有 `!= null` 守卫；AC-5/6 交叉验证订单表零变化 |
| 无单数据混入按订单维度统计 | 对账单金额偏差 | 对账单 `join po_order` 天然排除（实测），AC-10 专门验；导出显式标「无单」 |
| 无单出库不走 `shipOut()` | 误释放销售订单锁定 | 明确只调 `change(-qty)`；`change()` 内部 `after >= lockedQty` 兜底，AC-6 验 `locked_qty` 不变 |
| DDL 未落库/新机器重建又变 NOT NULL | 接口 500 | 线上 SQL + 两份建库脚本同步改；验收脚本前置检查 `is_nullable=YES` |
| 并发重复过账 | 库存双扣 | 无单分支加单据行锁（FR-7），AC-11 验「恰好 1 次成功」 |

**回滚方案**：代码层面删除两个新增 BO、两个 Controller 方法与 `post()` 无单分支、前端新增文件，
重新打包即可；数据层面已落库的无单单据如需清除，按 `order_id is null` 删主子表，
并按 `biz_no` 删除对应 `inv_stock_log` 流水后重算 `inv_stock.qty`。
DDL 若需回退，先确认无 `order_item_id is null` 的行再改回 NOT NULL（**有数据则不可直接回退**）。

**已知遗留（不虚标完成）**：有单流程的 `post()` / `reverse()` 仍用无锁 `selectById`，
并发重复过账/红冲的隐患与 M2-05 修复前同类；本轮只在无单分支加行锁，有单并发留待单独一轮。

## 11. 开放问题

1. **设计稿 D1「是否放开明细订单行关联」→ 本 spec 定案：放开**。
   实测两张明细表 `order_item_id NOT NULL`，不放开则方案 B 无法落地，属必需变更，无其他选项。
2. **设计稿 D2「是否记录往来单位」→ 本 spec 定案：D2-B 不加列**。
   采用设计稿建议，样本量小、备注够用，且需求基线明确无单不参与按订单维度统计；避免为低频场景扩表。
3. **设计稿 §5.2「post() 加分支属于对已实现代码的修改，需要确认」→ 本 spec 定案：加，且只加早返回分支**。
   实测 `orderId == null` 时现有 `post()` 必然失败，无单过账无替代路径；分支前置保证有单代码零改动。
4. 无单单据要不要独立单号前缀？→ 不要，复用 `RK`/`SH` 前缀，列表用「无单」标签区分（避免新增枚举与报表分支）。
5. 无单出库要不要预占库存？→ 不要，非目标；`change()` 已保证不动 `locked_qty`。

## 12. 依据

- `docs/需求基线.md` §1（能不能替代 Excel）、§8（出入库均可无单）
- `docs/design/M2-04-无单收发货.md`（方案 B、D1/D2、§8 测试设计）
- `docs/sdd/specs/M2-03-单据红冲/spec.md` FR-12/FR-13、AC-10（本轮收口对象）
- `docs/落地差距清单.md` P0-5、§5 下一轮顺序
- `docs/sdd/specs/M2-05-库存调拨/spec.md`（行锁防并发、验收脚本与回归口径）
