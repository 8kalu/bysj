# M2-05 库存调拨 — 规格说明

## 0. 元信息

| 项 | 值 |
|---|---|
| 编号 | M2-05 |
| 状态 | done |
| 所属阶段 | M2 |
| 关联路线图项 | ROADMAP M2-5 库存调拨（原定 11-08，已逾期，本轮补） |
| 关联表 | 新增 `inv_transfer`、`inv_transfer_item`；读写 `inv_stock`、`inv_stock_log`；只读 `md_item`、`md_warehouse` |
| 关联接口 | `GET /erp/transfer/list`、`GET /erp/transfer/{id}/items`、`POST /erp/transfer`、`POST /erp/transfer/post/{id}`、`POST /erp/transfer/reverse/{id}`、`POST /erp/transfer/export` |
| 创建日期 | 2026-11-10 |

## 1. 背景与问题

**实测结果（2026-11-10，非凭记忆）**：

| 检查 | 结果 |
|---|---|
| 库存业务类型枚举 | `vendor/RuoYi-Vue-Plus/ruoyi-modules/ruoyi-erp/.../domain/enums/StockBizType.java:20-21` 已有 `TRANSFER_IN` / `TRANSFER_OUT` |
| 库存流水页 | `vendor/plus-ui/src/views/erp/stockLog/index.vue:111-112` 已有「调拨入/调拨出」筛选项 |
| 调拨单据 | 全仓 grep `inv_transfer`、`/erp/transfer` → **0 命中**；`data/schema/` 三份 DDL 均无调拨表 |
| 数据库实况 | `ry-erp` 有 5 个仓库（2000001 深圳中心仓 ~ 2000005 法兰克福海外仓）；`inv_transfer` 表不存在；`sys_menu` 80~89 已占、90~96 空闲 |
| 唯一库存入口 | `InvStockService.java:51-101` 的 `change()` 会加行锁 + 写流水 + 校验 `after >= lockedQty`，具备承接调拨的条件 |

**问题**：货物从深圳仓挪到义乌仓，当前只能改数据库，或伪造一张「采购入库 + 销售出库」。
前者让 `inv_stock` 与 `inv_stock_log` 对账错位（`/erp/stock/check` 不再为 0），
后者凭空污染采购/销售单据与供应商对账单金额。
这与需求基线 §3「库存：余额、流水、预警、调拨」和 §1「能不能替代 Excel」直接冲突。

## 2. 目标

1. 能开出**调拨单**（源仓 / 目标仓 / 日期 / 多行物料），过账后两个仓库余额一减一增、总库存守恒，且 `inv_stock_log` 留下一进一出两条可追溯流水。
2. 开错能**红冲**：两仓库存回到过账前，流水再留两条反向记录；重复过账/重复红冲被拒绝。
3. 全流程结束后 `/erp/stock/check` 仍为 0，且既有采购、销售、红冲、对账回归不退化。

## 3. 非目标

- 不做审批流 / 二人复核（需求基线 §5 明确排除「审批流」；§5 待决项 3 在本 spec 定案，见 §11）。
- 不做在途库存、调拨建议、智能补货、盘点单（需求基线 §3/§5、`docs/07` §4）。
- 不做批次 / 效期 / 序列号（D17），沿用 `InvStockService` 的 `batch_no='-'`。
- 不做成本重算、跨仓运费、汇率 / 金额字段：调拨不改变资产总额，`amount_base` 与对账单无关。
- 不做调拨单的编辑 / 物理删除：纠错走「红冲后重开」，与 M2-03 口径一致。
- 不改动任何既有采购 / 销售 / 入库 / 出库接口，避免回归已绿链路。
- 不做 Excel 文件导入（D19）；明细录入只支持手工选物料 + 文本批量粘贴。
- 不做无单调拨、客户/供应商维度的调拨统计。

## 4. 场景与用户故事

**主流程**：作为单人使用者，我希望把深圳中心仓的 20 件 SKU-A 挪到义乌集货仓时，
新建一张调拨单选源仓/目标仓、粘贴两行明细、确认过账；
以便两个仓的余额和流水自动对上，月底对账不必再打开 Excel 手算挪货。

**异常流程 1**：作为使用者，我在源仓只剩 5 件、其中 3 件已被销售订单锁定时试图调拨 4 件，
希望系统直接拒绝并保持两仓库存与流水零变化，而不是把库存扣成负数或吃掉已锁定量。

**异常流程 2**：作为使用者，我发现调拨单目标仓填错，希望红冲该单后重开一张，
仓库余额回到过账前，且原单与红冲流水都能在库存流水页按单号查到。

## 5. 功能需求（FR）

| 编号 | 需求 | 优先级 |
|---|---|---|
| FR-1 | 新增两张业务表 `inv_transfer`（主表）/ `inv_transfer_item`（明细），DDL 幂等可重复执行 | P0 |
| FR-2 | 状态机：`0` 草稿 → `1` 已过账 → `2` 已红冲；草稿不动库存，只有 `1` 能红冲 | P0 |
| FR-3 | 建单校验：源仓 ≠ 目标仓、两仓均存在、明细非空、每行数量 > 0、物料存在；同一物料多行自动合并数量 | P0 |
| FR-4 | 建单时生成唯一单号（前缀 `TR` + yyyyMMdd + 雪花 ID 后 8 位），复用 `ErpNoGenerator` | P0 |
| FR-5 | 过账在同一事务内：逐行先源仓 `-qty`（`TRANSFER_OUT`）、再目标仓 `+qty`（`TRANSFER_IN`），`biz_no` 均为调拨单号 | P0 |
| FR-6 | 过账库存校验走 `InvStockService#change()` 既有行锁：源仓可用量（`qty - locked_qty`）不足时整体回滚，绝不产生负库存或单边流水 | P0 |
| FR-7 | 过账不改动 `locked_qty`；草稿阶段不预占库存，过账时按实时可用量校验 | P0 |
| FR-8 | 红冲：源仓 `+qty`、目标仓 `-qty`，两笔流水统一记为新增类型 `TRANSFER_REVERSE`；写红冲时间/人/原因/类型 | P0 |
| FR-9 | 幂等保护：重复过账报「该调拨单已过账，不能重复过账」，重复红冲报「该调拨单已红冲，不能重复红冲」，草稿红冲被拒绝 | P0 |
| FR-10 | 分页列表支持单号 / 源仓 / 目标仓 / 状态筛选；明细接口按单号返回行；列表与明细沿用 `create_dept`/`create_by` 行级权限 | P1 |
| FR-11 | 导出 Excel：按当前筛选条件输出调拨明细行（单号、日期、源仓、目标仓、物料、数量、状态） | P1 |
| FR-12 | 前端页面：列表 + 新建弹窗（含 2 列文本批量粘贴）+ 明细抽屉 + 过账二次确认 + 红冲弹窗 + 导出 + 打印 | P1 |
| FR-13 | 库存流水页补齐 `TRANSFER_REVERSE`（及既有 `PURCHASE_REVERSE`/`SALE_REVERSE`）筛选项，保证调拨/红冲流水可见 | P1 |
| FR-14 | 权限点 `erp:transfer:{list,query,add,post,reverse,export}`，菜单落库且不授予 `test1/test2` 测试角色 | P0 |

## 6. 数据变更

| 表 | 变更 | 字段 | 类型 | 可空 | 默认值 | 说明 |
|---|---|---|---|---|---|---|
| `inv_transfer` | 新表 | `id` | bigint | 否 | — | 主键，雪花 ID |
| `inv_transfer` | 新表 | `transfer_no` | varchar(64) | 否 | — | 唯一索引 |
| `inv_transfer` | 新表 | `from_warehouse_id` / `to_warehouse_id` | bigint | 否 | — | 源仓 / 目标仓 |
| `inv_transfer` | 新表 | `transfer_date` | date | 否 | — | 调拨日期 |
| `inv_transfer` | 新表 | `status` | char(1) | 否 | '0' | 0 草稿 / 1 已过账 / 2 已红冲 |
| `inv_transfer` | 新表 | `operator_id` / `post_time` | bigint / datetime | 是 | null | 经办人 / 过账时间 |
| `inv_transfer` | 新表 | `reverse_time` / `reverse_by` / `reverse_reason` / `reverse_type` | datetime / bigint / varchar(255) / varchar(20) | 是 | null | 红冲四要素，与 M2-03 对齐 |
| `inv_transfer` | 新表 | `remark` / `del_flag` | varchar(255) / char(1) | 是 | null / '0' | 逻辑删除 |
| `inv_transfer` | 新表 | `create_dept` / `create_by` / `create_time` / `update_by` / `update_time` | — | 是 | null | 继承 `BaseEntity`，行级权限依赖 |
| `inv_transfer_item` | 新表 | `id` / `transfer_id` / `item_id` / `qty` / `remark` | bigint / bigint / bigint / decimal(18,4) / varchar(255) | 否(前4) | — | 明细行，`qty` 建单时合并同物料 |
| `StockBizType` | 代码枚举新增 | `TRANSFER_REVERSE` | — | — | — | 「调拨红冲」，与 `PURCHASE_REVERSE`/`SALE_REVERSE` 同一风格 |
| `sys_menu` | 菜单数据 | 90~96 | — | — | — | 1 个 C 菜单 + 6 个 F 权限点，`data/sql/erp_transfer_menu.sql` |

**兼容性**：两张表都是空表，无历史数据回填；`inv_stock`、`inv_stock_log` 不加列、不改字段；
既有 `po_*` / `so_*` / `md_*` 表零改动。新增流水使用既有 `biz_type varchar(32)`，长度足够。
DDL 用 `create table if not exists`，可重复执行；菜单 SQL 按 `menu_id` 先删后插，幂等。

## 7. 接口变更

| 方法 | 路径 | 权限点 | 入参 | 出参 | 说明 |
|---|---|---|---|---|---|
| GET | `/erp/transfer/list` | `erp:transfer:list` | `transferNo` / `fromWarehouseId` / `toWarehouseId` / `status` + `PageQuery` | `R<PageResult<InvTransfer>>` | 分页列表 |
| GET | `/erp/transfer/{id}/items` | `erp:transfer:query` | 路径 id | `R<List<InvTransferItem>>` | 明细 |
| POST | `/erp/transfer` | `erp:transfer:add` | `TransferSaveBo`（from/to/date/remark/items[]） | `R<Long>` | 建草稿 |
| POST | `/erp/transfer/post/{id}` | `erp:transfer:post` | 路径 id | `R<Void>` | 过账事务 |
| POST | `/erp/transfer/reverse/{id}` | `erp:transfer:reverse` | 路径 id + `reason` + `reverseType` | `R<Void>` | 红冲事务 |
| POST | `/erp/transfer/export` | `erp:transfer:export` | 同列表筛选 | Excel 二进制 | 明细导出 |

`TransferSaveBo`：`fromWarehouseId`、`toWarehouseId`、`transferDate` 必填；
`items` 至少一行，每行 `itemId` 必填、`qty > 0`。校验失败返回业务异常（`code != 200`），不落任何数据。

## 8. 权限与数据范围

- 沿用 RuoYi `@SaCheckPermission`，6 个权限点；菜单只落库、不授予 `test1/test2`，保证「无权限 403」可验。
- 列表查询方法加 `@DataPermission(create_dept/create_by)`，与 `PurchaseReceiptService#queryPage` 一致；
  **过账 / 红冲 / 明细等写操作方法不加**，避免数据权限拦截 `selectById` 导致事务内误判。
- 库存余额 `inv_stock` 是公司共享资产，不做部门过滤（沿用 `InvStockService` 既有注释口径）。
- 单人自用（D21），不引入角色定制 / 字段级隐藏。

## 9. 验收标准（AC）

- **AC-1** 建草稿成功且两仓库存、`locked_qty`、流水行数均不变；列表状态为草稿、明细行数与合并后数量正确｜验证：`scripts/erp_transfer_test.py#draft_no_stock_change`
- **AC-2** 源仓=目标仓 / 仓库不存在 / 物料不存在 / 数量 ≤ 0 / 明细为空 五类非法入参全部被拒且不落数据｜验证：`scripts/erp_transfer_test.py#validation_reject`
- **AC-3** 过账后源仓 `-qty`、目标仓 `+qty`、两仓合计不变，新增 2 条 `TRANSFER_OUT`/`TRANSFER_IN` 流水且 `biz_no` = 调拨单号｜验证：`scripts/erp_transfer_test.py#post_two_legs` + `#db_log_crosscheck`
- **AC-4** 重复过账被拒绝；草稿单红冲被拒绝；红冲后重复红冲被拒绝｜验证：`scripts/erp_transfer_test.py#idempotent_guard`
- **AC-5** 源仓库存不足（含已锁定量）时过账失败，两仓库存与流水零变化（事务整体回滚）｜验证：`scripts/erp_transfer_test.py#insufficient_rollback`
- **AC-6** 红冲后两仓库存精确回到过账前，新增 2 条 `TRANSFER_REVERSE` 流水；`locked_qty` 全程不变｜验证：`scripts/erp_transfer_test.py#reverse_restore`
- **AC-7** 全流程结束 `/erp/stock/check = 0`，且 DB 直接汇总 `inv_stock_log.change_qty` 与 `inv_stock.qty` 逐仓一致｜验证：`scripts/erp_transfer_test.py#stock_reconcile`
- **AC-8** 无权限的 `test` 账号访问列表 / 建单 / 过账均返回 403，`admin` 返回 200｜验证：`scripts/erp_transfer_test.py#permission`
- **AC-9** 导出接口返回合法 xlsx（含 `xl/worksheets`）且包含本期调拨明细｜验证：`scripts/erp_transfer_test.py#export`
- **AC-10** 并发对同一物料过账两张调拨单不出现负库存、总库存守恒、无重复过账｜验证：`scripts/erp_transfer_test.py#concurrency`
- **AC-11** 前端生产构建通过且产物含调拨页面；调拨 2 列粘贴解析单测全绿｜验证：`pnpm exec vite build --mode production --outDir <独立目录>` + `pnpm exec vitest run src/utils/__tests__/erpPaste.test.ts`
- **AC-12** 既有 9 组回归脚本与双币守门零 FAIL，`sdd_check.py --all` 全 PASS｜验证：回归脚本输出 + `python scripts/sdd_check.py --all`

## 10. 风险与回滚

| 风险 | 影响 | 应对 |
|---|---|---|
| 一进一出写在不同仓库，中途异常导致只减不增 | 账实不符 | 全部包在 `post()` 的单个 `@Transactional` 内；`change()` 自身也带事务，异常整体回滚；AC-5 专门验回滚 |
| 目标仓已无库存记录时 `change()` 走 insert 分支 | 与源仓 `for update` 形成锁顺序差异 | 固定「先源仓出、后目标仓入」顺序；单人自用并发极低，死锁由 MySQL 回滚 + 用户重试 |
| 红冲时目标仓的货已被销售出库 | 红冲失败、单据停在已过账 | 事务回滚并提示「库存不足」；不提供强制红冲（与 M2-03 一致） |
| 草稿与过账之间库存被销售单锁定 | 过账被拒 | 草稿不预占，过账按实时可用量校验（FR-7），spec 明示该语义 |
| 新流水类型前端筛不到 | 流水页看不到调拨红冲 | FR-13 补齐 `BIZ_TYPES` |
| 新表 DDL 未落库 | 接口 500 | 验收脚本前置检查表存在；DDL 幂等可执行两次 |

**回滚方案**：数据层面 `drop table inv_transfer_item, inv_transfer`（本轮新表，无历史数据），
删除 `sys_menu` 90~96 记录；若已有测试单据，先按 `biz_no` 删除 `inv_stock_log` 中
`biz_type in ('TRANSFER_IN','TRANSFER_OUT','TRANSFER_REVERSE')` 的流水并按流水重算余额。
代码层面删除新增 Java / TS / Vue 文件与 `StockBizType` 新增枚举项，重新打包即可，既有链路零改动。

## 11. 开放问题

1. **需求基线 §5 待决项 3「库存调拨是否需要二次确认或审批」→ 本 spec 定案**：
   不做审批流（单人自用、需求基线排除审批流），但**过账与红冲在前端做二次确认**（与 M2-03 红冲一致），
   后端不提供「直接过账」的快捷接口。该待决项至此关闭，需同步回写需求基线。
2. 调拨是否要计入在途库存？→ 不做（非目标），过账一次性完成两仓转移。
3. 是否需要「调拨单成本 / 运费」字段？→ 不做，调拨不改变资产总额，避免与 `amount_base` 口径混淆。
4. 红冲后是否允许原单再过账？→ 不允许，纠错走红冲后重开（与 M2-03 一致）。

## 12. 依据

- `docs/需求基线.md` §1（能不能替代 Excel）、§3（库存含调拨）、§5（排除审批流 / 批次 / 财务总账）、§5 待决项 3
- `docs/plans/ROADMAP.md` §3 M2-5（多仓挪货要有单据，否则账对不上）
- `docs/07-ERP功能对标与建设优先级.md:130`（`inv_transfer` 两仓一进一出，同一事务）
- `docs/sdd/specs/M2-03-单据红冲/spec.md`（状态机 0/1/2、红冲四要素、权限收敛口径）
- `docs/落地差距清单.md` P0-4
