# 项目总账（PROGRESS）

> **这是唯一的事实来源。** 每次会话结束前更新这里；
> 新决策追加到 §4；新完成的模块写进 §3 并附验证方式。
> 目的：上下文丢失后，任何人（包括未来的我）能在 5 分钟内接着干。

最后更新：**2026-10-31 18:20**

---

## 1. 一句话与当前阶段

**在做**：一个自己长期使用的**跨境 ERP**，外加挂在它上面的**业务员智能工作台**（毕设题目）。
**当前阶段**：**Sprint 1 完成 12/12** —— 采购与销售两条链路全通且有页面，库存流水可追溯，首页看板 + 工作台待办都接真实数据。
**下一件事**：二选一 ——
- ERP：按 [ROADMAP](docs/plans/ROADMAP.md) 推进 M2（对账单 / 调拨 / 红冲）
- 工作台：C-2/C-3（草稿持久化到 Redis、取消生成），然后接 P2 产物协议

---

## 2. 运行环境快照

| 项 | 值 |
|---|---|
| 数据库 | MySQL 8.0.45，库 **`ry-erp`**，账号 `ruoyi` / `ruoyi123` |
| 老库 | `ry-vue`（5.x schema，**保留未动**，勿删） |
| Redis | 5.0.14.1，`127.0.0.1:6379`，密码 `ruoyi123`，二进制在 `.cache/redis/` |
| 后端 | RuoYi 6.0.0 + `ruoyi-erp` 模块，http://127.0.0.1:8080 |
| 前端 | plus-ui 6.X-Vue，http://localhost |
| 助理服务 | Python FastAPI，http://127.0.0.1:8000 |
| JDK | 21（`C:\Program Files\Java\jdk-21`） |
| Python | 3.12（DSH 自带），依赖在 `assistant/libs/` |

### 启动顺序

```powershell
.\deploy\start-redis.ps1        # 1) Redis
.\deploy\start-backend.ps1      # 2) 后端（含 --api-decrypt=false --captcha=false）
.\deploy\start-frontend.ps1     # 3) 前端（dev，80）
cd assistant; .\run.ps1         # 4) 助理（可选）

# 改完 Java 后一键重建（停→打包→启动→等就绪），约 50 秒
.\deploy\rebuild-backend.ps1
.\deploy\rebuild-backend.ps1 -SkipPackage   # 只重启，约 24 秒
```

> 脚本若被策略拦：`powershell -ExecutionPolicy Bypass -File .\deploy\xxx.ps1`

登录：`admin` / `admin123`，测试账号 `test` / `test1`（密码 `666666`）。

---

## 3. 已完成（含验证方式）

### 3.1 ERP 基座

| 模块 | 内容 | 验证 |
|---|---|---|
| 环境 | 新建 `ry-erp`，导入 RuoYi 6.0.0 四份 SQL + 业务表 | 服务能起、能登录 |
| 业务表 | 10 张：md_item / md_supplier / md_warehouse / inv_stock / inv_stock_log / po_order / po_order_item / po_receipt / po_receipt_item / ai_audit_log | `data/schema/erp_schema.sql` |
| 种子数据 | 物料 200、供应商 50、仓库 5、库存 200、流水 200、订单 2 | `data/sql/seed_master.sql` |
| 三个事务 | 订单审核、入库过账（五表一事务）、订单关闭 | `scripts/erp_e2e_test.py` 13 项全 OK |
| 库存 | 只记流水、余额可对账 | `GET /erp/stock/check` 返回 0 |
| 状态机 | 0 草稿 → 1 已审核 → 2 部分入库 → 3 全部入库 → 4 已关闭 | 单测 9 个用例 |
| 代码生成 | 物料/供应商/仓库/库存余额 4 套 CRUD + 前端页面 | `scripts/check_crud_api.py` |
| 采购订单页面 | 手写主子表页面：建单/审核/关闭/明细抽屉 | http://localhost → ERP 管理 → 采购订单 |
| 数据权限 | 采购订单、入库单、库存流水按 `create_dept`/`create_by` 过滤 | `erp_permission_test.py`、`erp_receipt_perm_test.py` |
| 并发控制 | 两层行锁挡住超收与重复过账 | `erp_concurrency_test.py` |
| **销售订单** | 建单/审核（占库存）/关闭，明细抽屉显示已发与未发 | http://localhost → ERP 管理 → 销售订单 |
| **销售出库** | 出库单创建 + 过账（释放预留→扣库存→回写已发→刷新订单状态） | `scripts/erp_shipment_test.py` **17 项全 OK** |
| **出库单页面** | 列表 / 明细 / 过账 | http://localhost → ERP 管理 → 出库单 |
| **系统裁剪** | 删运维/代码生成/工作流/demo/AI 模块，只留系统管理+ERP | 模块 41→29，jar 250MB→146MB，启动 18.7s→17.3s |
| **采购入库单页面** | 选待收货订单→带出待收明细→建单→过账 | http://localhost → ERP 管理 → 入库单 |
| **首页看板** | `/erp/dashboard/summary`：本月采购/销售、库存总额、预警、5 类待办、最近单据 | `views/index.vue` 已替换为 ERP 看板 |
| **库存流水页面** | 按物料/仓库/类型/单号/日期过滤，显示库存与锁定的前→后变化 | `GET /erp/stock/log/list`（已扩参） |
| **出库并发** | 两张出库单同时过账同一行：恰好一张成功，库存只扣一次 | `scripts/erp_shipment_concurrency_test.py` **6 项全 OK** |
| **工作台待办** | 左栏 6 项计数改为真实数据（复用看板接口） | `views/erp/workbench/index.vue` |
| **单据打印** | 四个单据页统一「打印」：A4 版式、公司抬头、明细、合计、签字栏；打印时隐藏系统界面 | `views/erp/components/DocPrint.vue`，浏览器可直接另存为 PDF |
| **主数据补字段** | 客户/供应商加地址、税号；仓库补地址（实体早有、表里缺，属修复） | 打印单据已带地址/税号/联系人 |
| **Excel 导出** | 四张单据按当前筛选导出明细 xlsx（一行一条明细），带数据权限 | 实测 4/4 有效：采购 24 行 / 销售 5 / 入库 11 / 出库 4 |
| **库存预警页** | 可用量低于安全库存的物料清单，按缺口排序 | 看板 KPI 可点击进入 |
| **单据红冲（有单）** | 入库/出库已过账单据可红冲：回退库存、回退订单行、刷新状态、留痕（原因+类型） | `scripts/erp_reverse_test.py` **17 项全 OK** |

### 3.2 知识库与智能助理

| 模块 | 内容 | 验证 |
|---|---|---|
| 知识库 | `kb_doc` / `kb_chunk`，MySQL ngram 全文索引，3 篇文档 16 个条款块 | `data/schema/kb_schema.sql` |
| 中文检索 | "延迟交货" 命中「采购管理制度 第三章 第十二条」排第一 | 建表脚本末尾的验证 SQL |
| 助理服务 | FastAPI + 8 个工具 + Agent Loop + 审计 | `assistant/README.md` |
| 工具连通 | 订单/库存/供应商/KPI/文档检索 全部连真实数据 | `scripts/assistant_smoke_test.py` |
| 草稿闭环 | 草稿 → 确认 → 落库 → 一次性令牌防重放 | `scripts/assistant_draft_test.py` |
| 审计 | 每次对话落 `ai_audit_log` | `GET /audit/{sessionId}` |
| **SSE 流式** | `POST /chat/stream` 推 `step_start`/`step_end`/`block`/`done` | `scripts/assistant_sse_test.py` |
| **三栏工作台** | `views/erp/workbench/index.vue`，接真实 SSE，渲染 6 种产物块 | http://localhost → ERP 管理 → 智能工作台 |

### 3.3 当前数据量

```
md_item 200 | md_supplier 50 | md_warehouse 5
inv_stock 200+ | inv_stock_log 210+ | po_order 18+
kb_doc 3 | kb_chunk 16 | ai_audit_log 若干
```

---

## 4. 决策记录（改了就在这里追加，别口头改）

| # | 决策 | 状态 |
|---|---|---|
| D1 | 底座用 **RuoYi-Vue-Plus 6.X**（JDK 21 / Spring Boot 4.1.1） | ✅ |
| D2 | **不做完整 ERP**，只建够业务与助理用的底座 | ✅ |
| D3 | 助理服务 **Python + FastAPI**（曾倾向 Java，2026-10-18 改为 B 方案） | ✅ 已变更 |
| D4 | **不二开 piagent**，自研薄 Agent Loop | ✅ |
| D5 | 写操作只做「采购草稿」，模型不得直接改数据 | ✅ |
| D6 | 数据权限复用 `@DataPermission`，落在 `create_dept` / `create_by` | ✅ |
| D7 | **库存余额不加部门过滤**（共享资产），库存流水加 | ✅ |
| D8 | RAG v1 用 **MySQL ngram 全文检索**，不引入向量库 | ✅ |
| D9 | 新建 `ry-erp` 库，`ry-vue` 老库原样保留 | ✅ |
| D10 | 单 Agent Loop，**RAG 是工具不是页面** | ✅ |
| D11 | Agent 输出**结构化产物块**，不是纯文本 | ✅ |
| D12 | Python 依赖装在工作区外再复制进来（工作区 ACL 禁止 pip 删临时目录） | ✅ |
| D13 | 论文类型选「毕业设计」（终稿需传代码） | ✅ |
| D14 | 本科不做 LoRA 微调 | ✅ |
| D15 | ~~暂不删除 workflow / snail-ai / snail-job / demo 模块~~ **已被 D16 取代** | ❌ |
| D16 | **执行裁剪**：删除代码生成/运维监控/工作流/demo/AI 模块与菜单，只保留「系统管理 + ERP」 | ✅ |
| D17 | **库存不做批次/效期**：按 SKU + 仓库 汇总，`batch_no` 恒为 `-` | ✅ 2026-10-31 |
| D18 | **成本用标准成本**：不重算均价，红冲只冲数量 | ✅ 2026-10-31 |
| D19 | **单据来源 = 手工 + 明细批量粘贴**，不做 Excel 文件导入 | ✅ 2026-10-31 |
| D20 | **双币记账**：原币 + 汇率快照 + 本位币，汇总用 `amount_base`；不建汇率表 | ✅ 2026-10-31 |
| D21 | **单人使用**：权限仅兜底与答辩演示，不做角色定制/字段级隐藏 | ✅ 2026-10-31 |
| D22 | **成本核算预留**：`inv_stock_log` 记 `unit_cost/amount`，为将来升级移动加权留数据 | ✅ 2026-10-31 |

> D17–D21 来自 2026-10-31 的「需求重推」（5 轮交互），整合结论见
> [docs/需求基线.md](docs/需求基线.md)，是后续所有 SDD spec 的上位约束。

> D15 原依据：实测关掉工作流后启动仅从 18.7s → 18.32s，删模块对速度几乎无影响。
> D16 决定（用户要求做本土化）：既然目的是「只要常规业务」，那就删干净——
> 模块 41→29，jar 250MB→146MB，启动 18.7s→17.3s，菜单 80 条运维项清零。
> 详见 [docs/08-模块取舍实测.md](docs/08-模块取舍实测.md)。

---

## 5. 关键坑（别再踩）

| 坑 | 现象 | 处理 |
|---|---|---|
| 工作区 ACL | pip/任何需要删临时子目录的操作都失败 | 装到 `C:\Users\zhanghan\erp-assistant\libs` 再复制进 `assistant/libs/` |
| 老库 schema | `sys_user.phonenumber` vs 6.0 的 `phone_number` | 用新库 `ry-erp`，不要升级老库 |
| 接口加密 | `/auth/login` 返回 403「没有访问权限」 | 启动加 `--api-decrypt.enabled=false`，前端 `.env.development` 同步 `VITE_APP_ENCRYPT=false` |
| 验证码 | 登录报「验证码已失效」 | 启动加 `--captcha.enable=false` |
| `selectPage` 重写 | 查询报 `Invalid bound statement` | 数据权限注解放在 **Service 方法**上，不要重写 Mapper 的 selectPage |
| 代码生成器 | `char(1)` 被识别成 Boolean | 生成前把 `status`/`del_flag` 的 javaType 改成 String |
| 生成器 `dataName` | PUT 报「数据源名称不能为空」 | 显式传 `"dataName": "master"` |
| pnpm | 符号链接栈溢出 | `--node-linker=hoisted` |
| 库存查询 | 多仓时读到别的仓的行 | 查询必须带 `warehouseId` |
| **实测很慢** | Vite dev 首屏 **105 个模块 / 23.8 MB** 未压缩 JS（含 sourcemap），每次进页面按需编译 | 实测别用 dev：`python scripts/serve_dist.py` 起 dist（8081），首屏 **1 个 JS 请求 / 429 KB gzip** |
| 生产包接口加密 | `.env.production` 默认 `VITE_APP_ENCRYPT=true`，与后端 `--api-decrypt=false` 冲突 | 已改为 `false`；真正上线时前后端一起打开 |
| **改 Java 后重建慢** | 打包 ~25s + 启动 ~20s ≈ 50s；瓶颈是重新生成 250MB 胖 jar，不是编译（只打 2 个模块也要 20.7s） | 用 `.\deploy\rebuild-backend.ps1` 一键完成；只改前端/Python 时**不用**重建后端 |
| **8081 登录 500** | 自写的 dist 反代只转发白名单头，丢了 `User-Agent`；RuoYi 登录用 hutool 解析 UA，null 直接 NPE → 「发生未知异常」 | 反代改为除逐跳头外全透传，并兜底默认 UA（`scripts/serve_dist.py` 已修） |
| **PowerShell 脚本跑不了** | 无 BOM 的 UTF-8 脚本在 PS 5.1 下中文注释导致解析失败；且默认执行策略禁止运行 | 已给所有 `.ps1` 加 BOM；运行用 `powershell -ExecutionPolicy Bypass -File xxx.ps1`，或先 `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| RuoYi 登录对 UA 敏感 | 缺 `User-Agent` 头时 `/auth/login` 抛 NPE 返回 500 | 任何脚本/反代调登录接口都要带 UA（浏览器天然有，不受影响） |
| **手写菜单导致白屏** | 直接 INSERT `sys_menu` 时把 `is_frame`/`is_cache` 写成 `1`/`0`（应为 `'N'`/`'Y'`），服务端就不会给一级目录补 `/`，路由 path 变成 `erp`，Vue Router 加顶级相对路径直接抛错 → **登录后白屏，控制台只有 VUE_ROUTER_R0010/R0011** | 菜单 SQL 里 `is_frame='N'`、`is_cache='Y'`；一级目录 `path` 不带 `/`，让服务端补 |
| **页面只能单根节点** | 往页面模板末尾加组件，报 `存在多个根节点: <div> <DocPrint>`，页面 500 | RuoYi 用 `<transition>` 包裹路由组件，模板必须**只有一个根元素**；新组件要放进根 `<div>` 内部 |
| **打印时单据被隐藏** | `@media print` 里对 `.el-overlay-dialog` 用了 `display:none`，结果单据本身也没了 | 祖先元素只能用 `visibility:hidden`（子元素可覆盖回 visible），并重置 overlay/dialog 为 `position:static` |

---

## 6. 下一步（按顺序，不要跳）

### Sprint 1 · 主链闭环（P0）— 🔄 进行中（5/12）

详见 [docs/plans/S1-销售订单与出库.md](docs/plans/S1-销售订单与出库.md)

| # | 任务 | 状态 | 说明 |
|---|---|---|---|
| 1 | `so_schema.sql`：4 张表 + 2 个视图 + 流水加列 | ✅ | `data/schema/so_schema.sql` |
| 2 | `InvStockService` 加 `reserve` / `release` / `shipOut` | ✅ | 锁定与物理库存分开记流水 |
| 3 | 客户主数据 CRUD（代码生成器） | ✅ | 5 条种子客户，菜单已挂 |
| 4 | 实体 / 枚举 / Mapper（SoOrder、SoOrderItem、SoShipment、SoShipmentItem） | ✅ | 77 个源文件编译通过 |
| 5 | `SalesOrderService`：create / audit / close / query | ✅ | 审核即占库存，关闭即释放 |
| 6 | `SalesShipmentService`：create / post | ⬜ | **下一步** |
| 7 | Controller + 权限菜单 | 🟡 | 销售订单已完成；出库单待做 |
| 8 | 前端销售订单页面 | ⬜ | 复制 `views/erp/po/` 改造 |
| 9 | 端到端脚本 | 🟡 | 销售订单已覆盖，出库部分待补 |
| 10 | 并发：两单抢同一订单行 | ⬜ | |
| 11 | 数据权限 | ✅ | `so_order` 已加（列表 + 详情） |
| 12 | 回归：采购链路 + 库存对账 | 🟡 | 对账 0；采购回归待跑 |

**已验证**（`scripts/erp_so_test.py`，2026-10-18）：

```
初始 qty=115 locked=0
[OK] 创建销售订单 → 草稿不占库存
[OK] 审核后锁定 +10，物理库存不变
[OK] 重复审核被拒绝
[OK] 可用量不足时审核失败（可用 105，需 155）
[OK] 失败后锁定量不变
[OK] 关闭后锁定释放回 0
[OK] 订单状态 = 4 已关闭
[OK] 库存对账 = 0
```

### Sprint 2 · 财务与库存（P0/P1）— ⬜

6. 汇率表 + 下单快照 · 7. 费用单 · 8. 调拨单 · 9. 库存预警 · 10. 供应商评分

### Sprint 3 · 报表与对账（P1）— ⬜

11. 三张基础报表 · 12. 对账单 · 13. 单号统一序列 · 14. SKU 级毛利

### 并行线 · 智能工作台 — 🔄 P1 设计稿已收

- ✅ **P1 工作台交互设计已交付并评审**：[docs/design/P1-工作台交互设计.md](docs/design/P1-工作台交互设计.md)
  （含 6 处调整意见、待办口径 SQL、4 个后端缺口）
- ✅ **C-1 已完成**：`/chat/stream` SSE，事件 `step_start / step_end / block / done / error`
- ✅ **三栏骨架已完成**：`views/erp/workbench/index.vue`
  - 左栏 Tab（待办/单据/供应商）+ 快捷技能 + 最近对象（localStorage 语义，内存版）
  - 中栏 上下文 chip + 消息流 + 工具步骤条 + 建议 chip + 输入框
  - 右栏 产物组（最多展开 3 组、超 10 组丢弃）+ 渲染 `table/citation_list/citation/kpi/draft/text`
  - 草稿「确认」走 `/draft/confirm`，带一次性令牌
- ⏳ 待发：P2 产物协议 / P3 Agent 规划 / P5 检索方案
- **剩余 3 个后端能力**（按顺序）：
  1. 草稿持久化到 Redis（否则「待确认草稿」进不了待办）
  2. 待办聚合接口 `GET /erp/workbench/todos`
  3. 取消生成（FastAPI 监听 disconnect）
- 已知不足：左栏待办计数目前是占位 `—`，等 C-2；「最近对象」没持久化，刷新即丢

---

## 7. 工作约定（防止发散）

1. **一次只做一件事**：按 §6 顺序推进，不并行开新模块。
2. **先落文档再写代码**：新模块先在 `docs/plans/` 写任务卡，评审后再动手。
3. **表结构只增不改**：已上线的 10 张表字段不动；新需求用新表或新字段（可为空）。
4. **每个模块必须带验证**：写完要有可重复执行的脚本或单测，写进 §3。
5. **决策落到 §4**：任何架构级决定，先写进这张表再执行。
6. **范围外的事不做**：平台 API 对接、刊登、广告分析、MRP、财务总账（见 docs/07）。
7. **三仓库提交**：改完用 `powershell -ExecutionPolicy Bypass -File scripts\commit-all.ps1 "M2-03 T5 xxx"`
   一次性提交「项目资产 / 后端 / 前端」，里程碑加 `-UpdateAnchor` 记录版本锚点（见 docs/vendor-versions.md）。
8. **需求走 SDD**：新功能先在 `docs/sdd/specs/` 写 spec，AC 经确认（reviewed）后才写代码；
   收口时 `python scripts/sdd_check.py --all` 必须全绿。见 [docs/sdd/README.md](docs/sdd/README.md)。

---

## 8. 文档地图

| 文件 | 内容 |
|---|---|
| [docs/01-环境搭建.md](docs/01-环境搭建.md) | 从零到能登录（含实际生效配置） |
| [docs/02-第一阶段任务.md](docs/02-第一阶段任务.md) | 早期任务清单（部分已完成） |
| [docs/03-业务模块说明.md](docs/03-业务模块说明.md) | 10 张表、状态机、三个事务、接口清单 |
| [docs/04-代码生成与前端页面.md](docs/04-代码生成与前端页面.md) | 代码生成器用法 + 采购订单页面 |
| [docs/05-权限与测试.md](docs/05-权限与测试.md) | 数据权限、单测、并发验证 |
| [docs/06-智能助理骨架与交接单.md](docs/06-智能助理骨架与交接单.md) | 助理服务现状 + 给设计方的交接单 |
| [docs/07-ERP功能对标与建设优先级.md](docs/07-ERP功能对标与建设优先级.md) | 市面 ERP 调研 + 差距表 + 不做什么 |
| [docs/08-模块取舍实测.md](docs/08-模块取舍实测.md) | workflow/snail 模块要不要删（含启动耗时实测） |
| [docs/design/P1-工作台交互设计.md](docs/design/P1-工作台交互设计.md) | **工作台三栏交互 + 6 处评审调整 + 待办口径** |
| [docs/plans/S1-销售订单与出库.md](docs/plans/S1-销售订单与出库.md) | **Sprint 1 可直接执行的任务卡** |
| [docs/plans/ROADMAP.md](docs/plans/ROADMAP.md) | **M1–M6 项目周期总纲（对齐开题/初稿/答辩）** |
| [docs/需求基线.md](docs/需求基线.md) | **需求基线 v1：五条关键口径 + 做/不做清单（上位约束）** |
| [docs/基建体检-2026-10-31.md](docs/基建体检-2026-10-31.md) | **基建体检：版本控制/迁移/编排三大欠账 + 修复顺序** |
| [docs/vendor-versions.md](docs/vendor-versions.md) | **三仓库版本锚点（后端/前端 commit + 恢复方法）** |
| [docs/design/M2-04-无单收发货.md](docs/design/M2-04-无单收发货.md) | **无单收发货设计（方案 B，含 D1/D2 待确认项）** |
| [docs/sdd/README.md](docs/sdd/README.md) | **SDD 开发规范：三层产物、状态机、五条硬规则** |
| [docs/sdd/specs/M2-03-单据红冲/](docs/sdd/specs/M2-03-单据红冲/) | **SDD 样板：红冲的 spec / plan / tasks** |
| [assistant/README.md](assistant/README.md) | 助理服务接口与产物块 |
