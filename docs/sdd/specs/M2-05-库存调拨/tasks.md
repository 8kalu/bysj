# M2-05 库存调拨 — 任务清单

**状态**：已完成（12/12）　｜　**最后更新**：2026-11-10

## 阶段一：数据与后端

- [x] **T1** 编写幂等 DDL `data/sql/erp_transfer_schema.sql`（两张新表）
  - 验证：DB 执行两次均成功，`information_schema` 查到 2 张表且列齐全
- [x] **T2** 编写菜单权限 SQL `data/sql/erp_transfer_menu.sql`（90~96，不授测试角色）
  - 验证：执行后 `sys_menu` 查到 7 条；`test` 账号访问列表返回 403
- [x] **T3** 新增实体 / BO / 导出 VO / `TRANSFER_REVERSE` 枚举 / `ErpNoGenerator#transferNo()`
  - 验证：`mvnw -B package -DskipTests` BUILD SUCCESS
- [x] **T4** 新增 Mapper + `InvTransferService`（建单 / 过账 / 红冲 / 查询 / 导出）
  - 验证：`scripts/erp_transfer_test.py#draft_no_stock_change`、`#post_two_legs`、`#reverse_restore` 全 OK
- [x] **T5** 新增 `InvTransferController`（6 个接口 + 6 个权限点）
  - 验证：admin 调 6 个接口均 200，test 调列表/建单/过账均 403

## 阶段二：前端

- [x] **T6** 扩展 `erpPaste.ts` 增加 `parseTransferPaste`（2 列）并补单测
  - 验证：`pnpm exec vitest run src/utils/__tests__/erpPaste.test.ts` 全绿
- [x] **T7** 新增 `api/erp/transfer/{types.ts,index.ts}` 与 `views/erp/transfer/index.vue`
  - 验证：独立 `outDir` 的 `vite build` 通过且产物含调拨页面文案
- [x] **T8** 库存流水页 `BIZ_TYPES` 补齐调拨红冲 / 采购红冲 / 销售红冲
  - 验证：构建产物含 `TRANSFER_REVERSE`

## 阶段三：验收

- [x] **T9** 编写 `scripts/erp_transfer_test.py`（AC-1~10，真实 API + DB 交叉验证 + 并发）
  - 验证：脚本全部检查项 OK 且 `exit 0`
- [x] **T10** 跑既有 9 组回归 + 双币守门 + `/erp/stock/check = 0`
  - 验证：所有回归脚本零 FAIL，守门 8 项全 OK
- [x] **T11** 全量构建校验（后端 jar / 前端产物 / sdd_check --all）
  - 验证：`mvnw` BUILD SUCCESS、`vite build` 通过、`sdd_check.py --all` 全 PASS
- [x] **T12** 更新台账 / PROGRESS / ROADMAP / README / 需求基线待决项，spec 标 done
  - 验证：`python scripts/sdd_check.py --list` 显示 M2-05 done 12/12 OK

---

## 完成记录

| 时间 | 内容 |
|---|---|
| 2026-11-10 | 立项；修 `scripts/sdd_new.py` 的 `PROJECT` 路径多拼 `/erp-ai` 导致模板目录找不到；实测确认调拨表不存在、菜单 90~96 空闲、5 个仓库 |
| 2026-11-10 | DDL + 菜单落库（各执行两次验幂等）；后端 10 个 Java 文件；`ErpNoGenerator#transferNo()`；`StockBizType` 加 `TRANSFER_REVERSE` |
| 2026-11-10 | 前端 `api/erp/transfer` + `views/erp/transfer/index.vue` + `parseTransferPaste`（vitest 16 项全绿）+ 流水页筛选项补齐 |
| 2026-11-10 | 验收 `scripts/erp_transfer_test.py` **44 项全 OK / exit 0**；回归 11 组零 FAIL；`mvn package`、独立 outDir 的 `vite build` 全通过 |
| 2026-11-10 | 实测发现并修复：`post()` 原用无锁 `selectById`，同一单据并发过账会双扣 → 新增 `InvTransferMapper#selectByIdForUpdate`，并发用例「恰好 1 次成功」通过 |
| 2026-11-10 | 测试脚本自身修复：中文红冲原因直接拼 URL 触发 ascii 编码错误，改为 `urlencode`；加 `cleanup_leftovers()` 保证可复跑 |
| 2026-11-10 | 全量回归跑完后**复跑**验收脚本仍全 OK / exit=0（基线库存已变，相对断言仍成立），确认脚本可重复执行 |
