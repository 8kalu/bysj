# M2-01 供应商对账单 — 实施计划

## 1. 方案概述

只读聚合，不新增业务表、不改状态机、不碰库存事务。
后端新增一个 `@Mapper` 注解 SQL 查询本期入库单据金额，Service 负责红冲取负与三种汇总，
Controller 暴露「查询」和「Excel 导出」两个接口；前端新增一个页面 + 一组 API；
菜单权限用幂等 SQL 落库。改动集中在新增文件，既有业务代码零修改。

## 2. 影响面

| 面 | 影响 |
|---|---|
| 后端 Java | 新增 6 个文件（Controller / Service / Mapper / 2 个 VO / 1 个 ExportVo）；既有文件 0 修改 → 回归风险低 |
| 前端 | 新增 `api/erp/statement/*`、`views/erp/statement/index.vue`；既有页面 0 修改 |
| 数据库 | 0 表结构改动；仅新增 3 条 `sys_menu`（87/88/89） |
| 打包 | 改了 Java，必须 `mvnw -B package -DskipTests` 重建 jar，否则新接口 404 |
| 既有回归 | 验收脚本会造采购单/入库单，增加库存；既有 9 组回归已按动态可用量编写，不受影响 |

## 3. 关键设计决策

1. **口径落在入库单，不落在采购订单**：红冲只作用于 `po_receipt`，只有按入库单统计才谈得上「红冲后净额」；采购订单金额只用于提供单价与汇率。
2. **金额 = 实收数量 × 订单行单价**：`po_receipt_item` 没有金额列，用 `real_qty × po_order_item.price` 还原；不取物料标准价，避免历史金额漂移。
3. **红冲不计入（不取负）**：红冲是把同一张已过账单据状态 `1→2`，**不是新增一张负单**；取负会让 `+100` 变 `-100`，净额双扣（2026-11-10 实测 812→612，正确应为 712）。因此在 Service 里把红冲行金额置 0、保留明细供追溯、所有汇总跳过该行。SQL 只负责取原始金额，逻辑集中可测。
4. **按 `receipt_date` 归期**：与单据打印件一致；跨月红冲冲减原月（FR-7），页面明示。
5. **inner join `po_order`**：无单入库单（`order_id is null`）天然排除，符合 M2-03 FR-13；M2-04 落地后无需改这里。
6. **不挂 `@DataPermission`**：与看板一致，避免聚合口径与列表口径不一致；单人使用（D21）。
7. **导出复用 `ExcelBuilder`**：不引入新依赖；导出是明细行，合计在页面上看。
8. **权限点 87/88/89**：避开已占用的 81~86 和已清理的 91/92；只授管理员，不授 test1/test2，让 AC-9 可验。

## 4. 实施步骤

| # | 步骤 | 产出 |
|---|---|---|
| 1 | SDD 三件套 | `spec.md` / `plan.md` / `tasks.md` |
| 2 | VO + Mapper + Service + Controller | 6 个 Java 文件 |
| 3 | 菜单权限 SQL 落库 | `data/sql/erp_statement_menu.sql` |
| 4 | 前端 API + 页面 | `api/erp/statement/*`、`views/erp/statement/index.vue` |
| 5 | 验收脚本 | `scripts/erp_statement_test.py`（AC-1~10） |
| 6 | 重建 jar + 起服务 + 全量验证 | 新 jar、真实 API 结果、9 组回归 |
| 7 | 文档同步 | 台账 / PROGRESS / ROADMAP / README / tasks 勾选 |

## 5. 测试策略

- **单测/静态**：`python -m py_compile scripts/*.py`、`python scripts/sdd_check.py --all`、前端 `vite build`（独立 outDir，避开 `dist/` 批量删除保护）。
- **真实 API 黑盒**：`scripts/erp_statement_test.py` 自建夹具（采购单 → 审核 → 入库 → 过账 → 红冲），
  逐条断言 AC-1~10；其中 AC-7 用一条 `order_id=null` 的临时入库单并在 `finally` 里删除。
- **交叉验证**：AC-8 用 pymysql 直接对 5 张表跑一遍等价 SQL，与接口返回金额比对，防止「接口自己算自己」。
- **防回归**：双币守门 `erp_currency_check.py` + 既有 9 组脚本全跑一遍；
  验收脚本新建单据统一显式 `currency:'CNY', exchangeRate:1`（外币夹具显式 7.12），不制造 rate=1 脏单。
- **权限**：test 账号 403、admin 200（AC-9）。
- 未跑运行时验证前，tasks 不勾、spec 不标 done（G5）。
