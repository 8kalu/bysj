# M2-01 供应商对账单 — 任务清单

**状态**：done（运行时验证全绿，见 §「验证记录」）　｜　**最后更新**：2026-11-10

> 先落文档再写代码；没有运行时验证不得勾选（G5）。对应 [spec.md](spec.md) AC-1~11。

## 阶段一：设计

- [x] **T1** SDD 三件套（spec 12 章 / plan 5 章 / tasks）与 AC-1~11 全部带「验证：」映射
  - 验证：`python scripts/sdd_check.py docs/sdd/specs/M2-01-供应商对账单` 通过

## 阶段二：后端

- [x] **T2** 新增 `StatementLineVo` / `SupplierStatementVo` / `StatementLineExportVo`
  - 验证：`mvnw -B package -DskipTests` 编译通过
- [x] **T3** 新增 `ErpStatementMapper`：按供应商+自然月聚合已过账/已红冲入库单
  - 验证：`scripts/erp_statement_test.py#db_crosscheck` 与直接 SQL 汇总一致
- [x] **T4** 新增 `ErpStatementService`：红冲单不计入（金额置 0，实测取负会双扣）、三种汇总、导出行
  - 验证：`#reverse_net` / `#summary` / `#currency_convert` 通过
- [x] **T5** 新增 `ErpStatementController`：查询 + 导出 + 权限点 + month 格式校验
  - 验证：`#month_isolation` / `#permission` / `#export` 通过
- [x] **T6** 新增幂等菜单 SQL 并落库（87/88/89）
  - 验证：执行后 `SELECT menu_id,perms FROM sys_menu WHERE menu_id BETWEEN …` 返回 3 行

## 阶段三：前端

- [x] **T7** 新增 `src/api/erp/statement/{index,types}.ts`
  - 验证：`vite build` 编译通过
- [x] **T8** 新增 `views/erp/statement/index.vue`：筛选、合计卡片、小计、明细、导出、打印
  - 验证：`vite build` 产物 chunk 含「供应商对账单」

## 阶段四：验证与收口

- [x] **T9** 新增 `scripts/erp_statement_test.py` 覆盖 AC-1~10
  - 验证：真实 API 运行，逐条 `[OK]`、结论「对账单链路正常」、`exit=0`
- [x] **T10** 重建 jar + 起 Redis/后端 + 全量回归（新脚本 / 双币守门 / 既有 9 组 / vitest / vite build）
  - 验证：零 FAIL；`erp_currency_check.py` 回归后复核仍全绿
- [x] **T11** 同步台账、PROGRESS、ROADMAP、README
  - 验证：`docs/落地差距清单.md` P0-3 标 ✅ 且写明证据；`sdd_check.py --all` PASS

## 验证记录（2026-11-10，全部真实运行）

| 项 | 结果 |
|---|---|
| `scripts/erp_statement_test.py`（新 jar，真实 API） | **20 项全 OK，exit=0**，结论「对账单链路正常」；AC-1~10 + month 格式 + `/erp/stock/check = 0` |
| `erp_currency_check.py` | 8 项全 OK；10 组回归后复核仍全绿 |
| 既有回归 9 组 | 采购 15 / 销售 13 / 出库 17 / 红冲 28 / 并发 6 / 出库并发 6 / 权限 8 / 入库权限 3 / CRUD 6，零 FAIL |
| 后端 `mvnw -B package -DskipTests` | BUILD SUCCESS（改红冲口径后重建一次） |
| 前端 `vite build`（独立 outDir） | 通过，产物 `statement-*.js` 含「供应商对账单」；`vitest` 11 项全 OK |

**按实测修正的设计**：红冲是把同一张单状态 1→2，不是新增负单；取负会双扣（812→612，正确 712）。
最终口径为「红冲行保留可追溯、金额置 0、所有汇总跳过」，spec FR-4 / AC-3 / plan 决策 3 已同步。

**遗留（不阻塞 done）**：`dist/` 未更新，8081 上仍是旧页面；客户（销售）对账单按 spec §11 明确不做；
跨月红冲按原单据月冲减（FR-7），页面已明示。
