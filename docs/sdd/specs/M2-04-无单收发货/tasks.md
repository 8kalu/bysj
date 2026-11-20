# M2-04 无单收发货 — 任务清单

**状态**：已完成（12/12）　｜　**最后更新**：2026-11-11

## 阶段一：数据与后端

- [x] **T1** 实测现状并立项 SDD 三件套（spec / plan / tasks），关闭设计稿 D1/D2
  - 验证：`python scripts/sdd_check.py --list` 显示 M2-04 reviewed 且检查 OK
- [x] **T2** 编写幂等 DDL `data/sql/erp_unordered_schema.sql`，同步 `erp_schema.sql` / `so_schema.sql`
  - 验证：线上执行两次均成功，`information_schema` 查两列 `is_nullable=YES`；建库脚本 grep 确认同步
- [x] **T3** 新增 3 个 BO（`UnorderedReceiptBo` / `UnorderedShipmentBo` / `UnorderedDocItemBo`）
  - 验证：`mvn -B package -DskipTests` BUILD SUCCESS
- [x] **T4** 两个单据 Mapper 加 `selectByIdForUpdate`；两个 Service 加 `createUnordered()` + `post()` 无单早返回分支
  - 验证：`scripts/erp_unordered_test.py#draft_*`、`#post_*`、`#concurrency` 全 OK
- [x] **T5** 两个 Controller 加 `POST /unordered`（复用 add 权限点）；导出 SQL 标注「无单」并修 statusText
  - 验证：admin 调两个端点均 200，无权限账号 403；导出 SQL 不丢无单明细

## 阶段二：前端

- [x] **T6** `api/erp/receipt` / `api/erp/shipment` 各加 unordered 方法
  - 验证：`vite build` 通过且产物含新方法调用
- [x] **T7** 入库/出库列表加「无单入库 / 无单出库」按钮与简化弹窗（含 2 列批量粘贴）、列表「无单」标签
  - 验证：独立 outDir 的 `vite build` 通过且产物含「无单入库」「无单出库」
- [x] **T8** `DocPrint.vue` 关联单号为空时显示「无单」
  - 验证：构建产物含「无单」文案，打印分支不显示数字 id

## 阶段三：验收

- [x] **T9** 编写 `scripts/erp_unordered_test.py`（AC-1~11，真实 API + DB 交叉验证 + 并发 + 403）
  - 验证：脚本全部检查项 OK 且 `exit 0`，复跑仍全绿
- [x] **T10** 给 `scripts/erp_reverse_test.py` 补 AC-10 无单红冲用例，M2-03 spec/tasks 收口标 done
  - 验证：`erp_reverse_test.py` 全 OK；`sdd_check.py --list` 显示 M2-03 done 17/17
- [x] **T11** 跑既有 12 组回归 + 双币守门 + `/erp/stock/check = 0` + 全量构建校验
  - 验证：所有回归零 FAIL；`mvn package` / `vite build` / `vitest` 全通过
- [x] **T12** 更新台账 / PROGRESS / ROADMAP / README / 设计稿状态 / memory，本 spec 标 done
  - 验证：`python scripts/sdd_check.py --all` 4 个 spec 全 PASS，文档 0 断链

---

## 完成记录

| 时间 | 内容 |
|---|---|
| 2026-11-11 | 立项：实测确认主表 `order_id` 已可空、两张明细表 `order_item_id NOT NULL`、`reverse()` 已兼容无单、`post()` 才是断点；对账单 inner join 已排除无单；导出 left join 会显示空白订单号 |
| 2026-11-11 | 关闭设计稿待决项：D1 定案放开明细关联、D2 定案 D2-B 不加往来单位列、§5.2 允许 `post()` 加前置早返回分支 |
| 2026-11-11 | DDL 线上执行两次验幂等（两列 `is_nullable=YES`）；`erp_schema.sql` / `so_schema.sql` 建库脚本同步 |
| 2026-11-11 | 后端 3 个 BO + 2 个 `selectByIdForUpdate` + 2 个 `createUnordered()` + 2 个 `post()` 无单早返回分支 + 2 个 Controller 端点；`reverse()` 未改；导出 SQL 标「无单」并修 statusText |
| 2026-11-11 | 前端共用组件 `UnorderedDocDialog.vue`（复用 `parseTransferPaste`）+ 两页面按钮/标签 + `DocPrint` 关联单号显示「无单」 |
| 2026-11-11 | `scripts/erp_unordered_test.py` **44 项全 OK / exit 0**；`erp_reverse_test.py` 补 AC-10 后 39 项全 OK；12 组回归零 FAIL；复跑仍全绿 |
| 2026-11-11 | 修 3 个真问题：JUnit `PurchaseFlowTest` 构造签名、`vite:check-transition` 单根节点 + outDir 预建、`test` 账号已有 add 权限（临时撤权验 403 后恢复） |
| 2026-11-11 | 台账 / PROGRESS / ROADMAP / README / 设计稿 / 需求基线同步；M2-03 spec 收口标 done 17/17 |
