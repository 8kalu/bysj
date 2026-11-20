# M2-03 单据红冲 — 任务清单

**状态**：已完成（17/17）　｜　**最后更新**：2026-11-11

> 本轮收口范围：前端状态/红冲入口、权限菜单可复现、验收脚本补齐 AC-4/5/7/8、文档同步。
> **范围外**：T0b 成本单价写入（D22 后续项，已移交 [落地差距清单](../../../落地差距清单.md) P1-5）。
> AC-10 无单红冲已于 2026-11-11 在 M2-04 落地后补测收口。

## 阶段一：数据与后端

## 阶段零：成本预留（前置，0.5 轮）

- [x] **T0a** `inv_stock_log` 增加 `unit_cost`、`amount`（可空），幂等 DDL
  - 验证：`alter_cost_reserve.sql` 连跑两次成功，`information_schema` 可见 2 列
> **范围说明**：原 T0b「成本单价写入」不属于红冲 AC-1~12 的验收范围，
> 已移出本 spec，归入 [落地差距清单](../../../落地差距清单.md) P1-5 单独排期（状态 🔄）。
- [x] **T0c** 文档补一句「成本核算预留」到需求基线（已完成）
  - 验证：`docs/需求基线.md` 第 7 章存在
- [x] **T1** 编写幂等 DDL：`po_receipt` / `so_shipment` 各加 `reverse_time`、`reverse_by`、`reverse_reason`
  - 验证：`data/sql/alter_reverse.sql` 连续执行两次均成功，`information_schema` 可见 6 个新列
- [x] **T2** `StockBizType` 增加 `PURCHASE_REVERSE`、`SALE_REVERSE`
  - 验证：`mvnw -pl ruoyi-modules/ruoyi-erp compile` 通过
- [x] **T3** 实体 `PoReceipt` / `SoShipment` 增加三个字段
  - 验证：编译通过，且 `GET /erp/receipt/list` 返回体出现 `reverseReason` 字段
- [x] **T4** `InvStockService` 增加红冲用库存变动方法（入库红冲带可用量校验）
  - 验证：2026-11-10 `erp_reverse_test.py` AC-5 实测「库存不足：出库后数量 603 小于已锁定 623」整单拒绝
- [x] **T5** `PurchaseReceiptService.reverse(id, reason)` 事务实现
  - 验证：`erp_reverse_test.py#AC-1/AC-2` 通过
- [x] **T6** `SalesShipmentService.reverse(id, reason)` 事务实现
  - 验证：`erp_reverse_test.py#AC-6` 通过
- [x] **T7** 两个 Controller 增加 `POST /reverse/{id}` + 权限点
  - 验证：admin 200；无权限账号 `code=403 没有访问权限，请联系管理员授权`（AC-8 实测）

## 阶段二：前端

- [x] **T8** 入库单/出库单列表状态映射增加 `2=已红冲`（含打印组件 `R_STATUS`）
  - 验证：独立 outDir 的 `vite build` 通过，产物 chunk 含「已红冲」；两页面状态下拉、列表标签、明细抽屉、打印抬头均为三态
- [x] **T9** 增加「红冲」按钮 + 原因分类 + 说明输入弹窗 + 二次确认
  - 验证：独立 outDir 的 `vite build` 通过，产物 chunk 含「已红冲」；按钮仅 `status='1'` 且 `v-hasPermi` 命中时出现，说明少于 2 字提交按钮禁用
- [x] **T10** 菜单 SQL：`erp:receipt:reverse`、`erp:shipment:reverse`
  - 验证：`data/sql/erp_reverse_menu.sql` 幂等执行；库中仅 85/86 两条 F 权限，测试角色授权 0 行

## 阶段三：验收

- [x] **T11** 编写 `scripts/erp_reverse_test.py`，补齐 AC-4 / AC-5 / AC-7
  - 验证：2026-11-10 真实 API 跑出 30 项全 OK（AC-1~9、11、12），结论「红冲链路正常」
- [x] **T12** 扩展 `scripts/erp_permission_test.py` 覆盖 AC-8
  - 验证：2026-11-10 真实 API 跑出 `test -> code=403`，结论「全部通过」
- [x] **T13** 跑回归：采购 e2e / 销售 e2e / 出库 / 权限 / 两组并发 / CRUD
  - 验证：2026-11-10 七个脚本 exit=0、FAIL 行数均为 0；`/erp/stock/check` = 0
- [x] **T14** 更新 `PROGRESS.md` 与本文档状态
  - 验证：`python scripts/sdd_check.py --all` 通过（同时修复了脚本 PROJECT 路径拼错导致 --list/--all 失效的 bug）
- [x] **T15** 补 AC-10 无单收发货红冲用例（M2-04 落地后收口）
  - 验证：2026-11-11 `scripts/erp_reverse_test.py` 真实 API 跑出 AC-10 全 OK；库存精确回退、订单字段零变化、`PURCHASE_REVERSE` 流水可查

---

## 完成记录

| 时间 | 内容 |
|---|---|
| 2026-10-31 | 建立 spec 与 plan，等待开工 |
| 2026-10-31 | DDL + 实体 + 枚举 + 红冲主体（有单）完成；17 项自测通过；回归全绿 |
| 2026-11-10 | 前端两页面 + 打印状态 + 两个 API 落地；红冲弹窗含原因分类、说明、二次确认 |
| 2026-11-10 | 发现库中已有 85/86 红冲权限且误授测试角色 → 清理重复 91/92、按 spec §8 收敛授权、SQL 固化 |
| 2026-11-10 | 后端补「已红冲」重复红冲提示语（AC-3 文案），`mvnw -B package -DskipTests` 重新打包成功 |
| 2026-11-10 | 验收脚本补 AC-4/5/7/8，30 项 + 7 组回归全绿；状态仍为 implementing，AC-10 移交 M2-04 |
| 2026-11-11 | M2-04 无单收发货落地；`erp_reverse_test.py` 补 AC-10（无单入库过账→红冲，库存回退、订单零变化）；T0b 移交 P1-5 后本 spec 17/17 全勾，状态标 done |

---

## 本轮验证记录（2026-11-10，真实环境）

| 项 | 命令 / 结果 |
|---|---|
| 环境 | Redis 6379 + MySQL 3306 + 后端 8080（新 jar）均启动；`--server.port=8080` 显式指定 |
| 红冲主验收 | `python scripts/erp_reverse_test.py` → 30 项 `[OK]`，结论「红冲链路正常」 |
| 权限 AC-8 | `python scripts/erp_permission_test.py` → 结论「全部通过」，test 403 / admin 业务错误 |
| 回归 | `erp_e2e_test.py` 15 OK、`erp_so_test.py` 13 OK、`erp_shipment_test.py` 17 OK、`erp_concurrency_test.py` 6 OK、`erp_shipment_concurrency_test.py` FAIL 0、`check_crud_api.py` 6 OK |
| 前端 | 独立 outDir 的 `vite build` 通过，DocPrint / receipt / shipment 三个 chunk 均含「已红冲」；标准 `pnpm build:prod` 被环境安全删除保护拦截（清空 `dist/assets` 387 文件超阈值），非代码错误 |
| SDD 自检 | `python scripts/sdd_check.py --all` 通过 |

> 注意：本机环境注入了 `SERVER__PORT=60211`，会把后端端口覆盖成 60211 导致启动失败；
> 启动必须显式带 `--server.port=8080`（或 `unset SERVER__PORT`）。
> 验收脚本还需绕开 HTTP 代理：
> `env -u http_proxy -u HTTP_PROXY -u https_proxy -u HTTPS_PROXY python scripts/xxx.py`
