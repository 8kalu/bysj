# M2-03 单据红冲 — 任务清单

**状态**：待开工（spec=reviewed）　｜　**最后更新**：2026-10-31

## 阶段一：数据与后端

## 阶段零：成本预留（前置，0.5 轮）

- [x] **T0a** `inv_stock_log` 增加 `unit_cost`、`amount`（可空），幂等 DDL
  - 验证：`alter_cost_reserve.sql` 连跑两次成功，`information_schema` 可见 2 列
- [ ] **T0b** `InvStockService.change` 增加可选单价参数 —— **签名已加，调用点仍传 null**，待采购入库传真实单价
  - 验证：新产生的库存流水 `unit_cost` 非空，且入库值等于采购单价
- [x] **T0c** 文档补一句「成本核算预留」到需求基线（已完成）
  - 验证：`docs/需求基线.md` 第 7 章存在
- [x] **T1** 编写幂等 DDL：`po_receipt` / `so_shipment` 各加 `reverse_time`、`reverse_by`、`reverse_reason`
  - 验证：`data/sql/alter_reverse.sql` 连续执行两次均成功，`information_schema` 可见 6 个新列
- [x] **T2** `StockBizType` 增加 `PURCHASE_REVERSE`、`SALE_REVERSE`
  - 验证：`mvnw -pl ruoyi-modules/ruoyi-erp compile` 通过
- [x] **T3** 实体 `PoReceipt` / `SoShipment` 增加三个字段
  - 验证：编译通过，且 `GET /erp/receipt/list` 返回体出现 `reverseReason` 字段
- [x] **T4** `InvStockService` 增加红冲用库存变动方法（入库红冲带可用量校验）
  - 验证：单测 `InvStockReverseTest` 覆盖"可用量不足拒绝"分支
- [x] **T5** `PurchaseReceiptService.reverse(id, reason)` 事务实现
  - 验证：`erp_reverse_test.py#receipt_reverse_stock` 与 `#receipt_reverse_order` 通过
- [x] **T6** `SalesShipmentService.reverse(id, reason)` 事务实现
  - 验证：`erp_reverse_test.py#shipment_reverse_stock` 通过
- [x] **T7** 两个 Controller 增加 `POST /reverse/{id}` + 权限点
  - 验证：`curl` 200；无权限账号 403

## 阶段二：前端

- [ ] **T8** 入库单/出库单列表状态映射增加 `2=已红冲`（含打印组件 `R_STATUS`）
  - 验证：页面上已红冲单据显示红色标签，打印标题栏状态一致
- [ ] **T9** 增加「红冲」按钮 + 原因输入弹窗 + 二次确认
  - 验证：点击弹出输入框，原因少于 2 字无法提交
- [ ] **T10** 菜单 SQL：`erp:receipt:reverse`、`erp:shipment:reverse`
  - 验证：`sys_menu` 有两条 F 类型记录，普通账号看不到按钮

## 阶段三：验收

- [ ] **T11** 编写 `scripts/erp_reverse_test.py` —— **已覆盖 AC-1/2/3/6/9/11/12，缺 AC-4/5/10**
  - 验证：脚本全部检查项 OK
- [ ] **T12** 扩展 `scripts/erp_permission_test.py` 覆盖 AC-8
  - 验证：无权限账号红冲返回 403/业务异常
- [x] **T13** 跑回归：采购 e2e / 销售 e2e / 权限 / 并发
  - 验证：四组脚本均通过，`/erp/stock/check` = 0
- [ ] **T14** 更新 `PROGRESS.md` 与本文档状态
  - 验证：`python scripts/sdd_check.py "erp-ai/docs/sdd/specs/M2-03-单据红冲"` 通过

---

## 完成记录

| 时间 | 内容 |
|---|---|
| 2026-10-31 | 建立 spec 与 plan，等待开工 |
| 2026-10-31 | DDL + 实体 + 枚举 + 红冲主体（有单）完成；17 项自测通过；回归全绿 |
