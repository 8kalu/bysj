# 项目总账（PROGRESS）

> **这是唯一的事实来源。** 每次会话结束前更新这里；
> 新决策追加到 §4；新完成的模块写进 §3 并附验证方式。
> 目的：上下文丢失后，任何人（包括未来的我）能在 5 分钟内接着干。

最后更新：**2026-12-22**

---

## 2026-12-22 工作台回答取证

- 常用采购、库存、供应商和金额问题直接查询 ERP。订单显示原币、单据汇率及本位币，库存区分账面、锁定与可用。超期数据或库存截断时明确核对范围。模型只在需要提取只读查询对象时参与。
- 制度与合同按资料范围检索并回读原文。分别记录实际使用的条款，库外实时汇率说明数据缺口。追问只使用本用户会话中已核对的对象，重新按当前权限查询。外币草稿等待用户补齐汇率，随后仍需人工确认。
- 演示库验证 18 道文档题的引用与标注一致，5 道库外题无误引用，7 道业务题通过，其中 5 道数字与 MySQL 独立真值一致。通过 10 个取证回归用例、41 项工具契约和人工确认、SSE、会话审计联调。真实 DeepSeek 参数提取待有 Key 后复测。[工作台取证与验证](assistant/README.md)

## 2026-12-21 工作台与论文实验

- ERP 首页和 14 个业务页面统一页面标题、间距与表格样式。工作台新增移动页签、条款原文、采购确认预览、会话回显与审计记录。
- 搜索和原文读取共用文档有效期规则。最终引用与候选分开显示。历史上下文按用户和会话从已完成的审计读取。人工确认的会话与采购单在同一事务登记。
- 真实 Qwen 对照中，直接提示词的制度题在 RAG 组达到 6/6，业务来源复验达到 4/6。保留初版过度拒答和直接提示词下的库外错误。[实验报告](docs/论文对照实验.md)
- 新库与升级、桌面和 390px 工作台、四次并发确认、汇率预览和取消审计均已复测。[答辩演示](docs/答辩演示.md)

## 2026-12-21 工程改造

- `bysj` 作为应用的开发入口。空库初始化和已有库升级使用 `deploy/init_db.py`，演示样本由新库的 `--demo` 选项导入。[环境搭建](docs/01-环境搭建.md)
- 首页按各列表权限统计，采购工具按数据库本位币汇总，库存余额只读并核对锁定流水。已确认的助理草稿重试返回原单，四个并发请求只生成一张订单。
- 停用生成器、演示、旧工作流和 Snail AI 的入口，移除 41 个关联文件和历史脚本。保留业务菜单、工作台和知识库。
- 复测覆盖 MySQL 8 空库与旧库升级、Java 单测、Vue 构建和类型检查、出入库和调拨回归、助理模拟查询与 SSE。30 题评测可执行，18 道检索题 Hit@1 为 88.9%，Recall@5 为 100%。论文的真实模型实验待复跑。

## 1. 一句话与当前阶段

**在做**：一个自己长期使用的**跨境 ERP**，外加挂在它上面的**业务员智能工作台**（毕设题目）。
**上一轮基线（2026-11-11）**：以下功能和验收记录供查阅。
M2 六业务模块（红冲 / 批量粘贴 / 双币 / 对账单 / 调拨 / 无单收发货）+ 助理侧设防（汇率 / 权限 5 洞）
+ 工作台闭环（**Redis 草稿 / 取消生成 / 真实 dist/**）全部落地，均有真实 API 验收脚本；
M3-01 `assistant_workbench_test.py` **38/38 全 OK**、13 组回归零 FAIL；
**M2-01/03/04/05/06 + M3-01 六个 spec 全部 `done`**。
**下一步（按优先级，用户要求「功能完全落地后再写开题报告」）**：
- ① P0-6 真实 LLM 联调（DeepSeek API Key，用户稍后提供）← 下一轮
- ② M3-4 评测集 / 语料扩充 / 混合检索与对照实验；开题报告等 P0 全部落地后再写
- ③ **M3-5 开题报告成稿**：尚未开始；学校《2027届本科毕业论文(设计)工作的通知》(2026教89) 已发布，
  12-01 是外部硬节点，具体截止日以学院进度安排表为准（**不因排在开发之后而拖延确认日期**）

> 完整差距台账见 [docs/落地差距清单.md](docs/落地差距清单.md)。**下一轮按台账推进，禁止重复开发已完成项**；
> 清单里「平台 API 对接 / 爬虫 / 独立向量库」已判定不做，不要重新捡回来。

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
| **单据红冲（有单）** | 入库/出库已过账单据可红冲：回退库存、回退订单行、刷新状态、留痕（原因+类型）；2026-11-10 补前端入口、打印状态与权限收敛 | `scripts/erp_reverse_test.py` **30 项全 OK**（AC-1~9/11/12）；`erp_permission_test.py` AC-8 返回 403 |
| **明细批量粘贴（M2-2）** | 采购/销售订单弹窗支持 Excel TSV/CSV 粘贴明细；表头自动跳过、错误整批拒绝，**不做** Excel 文件导入与错误行回填（D19） | `src/utils/erpPaste.ts` + `vitest` **11 项全 OK**（项目首个前端测试）；`vite build` 产物 po/so 两个 chunk 均含「批量粘贴」 |
| **双币收口（M2-3）** | so 页面补币种/汇率输入，两个页面按往来单位档案带出币种与上次汇率，外币汇率 ≤1 提交拦截；修正 po 3 张 + so 18 张 USD 单 `rate=1` | `data/sql/fix_exchange_rate.sql`（幂等）+ `scripts/erp_currency_check.py` **8 项全 OK**（含真实 API 抽样）；9 组回归后再复核仍全绿 |
| **供应商对账单（M2-4 / M2-01）** | `GET /erp/statement/supplier` 按供应商+自然月汇总已过账入库单：原币 × 汇率 = 本位币、按本位币合计、按供应商/币种小计、红冲单不计入、导出 Excel、前端页面 + 打印 | `scripts/erp_statement_test.py` **20 项全 OK**（AC-1~10，含 DB 交叉验证、403、xlsx）；`vite build` 产物含 `statement-*.js`；spec 标 `done` |
| **库存调拨（M2-5 / M2-05）** | 两张新表 `inv_transfer` / `inv_transfer_item`；草稿不动库存 → 过账一进一出同一事务（`TRANSFER_OUT`/`TRANSFER_IN`）→ 红冲两仓回退（`TRANSFER_REVERSE`）；6 个接口 + 6 个权限点；前端列表/新建（两列批量粘贴）/明细/过账二次确认/红冲/导出/打印 | `scripts/erp_transfer_test.py` **44 项全 OK / exit 0**（含并发行锁、库存不足回滚、403、xlsx、对账 0）；11 组回归零 FAIL；`vitest` 16 项全绿；`vite build` 产物含 `transfer-*.js`；spec 标 `done 12/12` |
| **无单收发货（M2-04）** | `POST /erp/receipt/unordered`、`POST /erp/shipment/unordered` 两个独立建单接口；`post()` 前置无单早返回分支（只动库存、不碰订单）；红冲复用既有 `reverse()`；列表/打印标「无单」；D1 放开明细 `order_item_id` 可空、D2-B 不加往来单位列 | `scripts/erp_unordered_test.py` **44 项全 OK**（AC-1~11，含 DB 交叉验证/并发/403/xlsx/对账 0）；`erp_reverse_test.py` 补 AC-10 后 39 项全 OK；12 组回归零 FAIL；spec 标 `done` |
| **助理侧设防（M2-06）** | 后端 `ErpRateRule`（外币必须显式有效汇率）；助理 `auth.py` HS256 验签 + ERP 活跃校验；主数据改按主键精确端点；草稿带真实币种/汇率/本位币/上次值，确认前可改；CORS 白名单、`/audit` 归属、`/debug/tool` 默认关闭、草稿 userId 归属 | `scripts/assistant_guard_test.py` **38 项全 OK / exit 0**（含回归 **50/50**）；`erp_currency_check.py` 8 项全 OK 且外币 rate=1 残留 0；13 组回归零 FAIL；`vite build` 产物含「汇率（确认前可改）」；spec 标 `done` |
| **工作台闭环（M3-01）** | 草稿从进程内存迁 Redis（`draft_store.py`，SETEX 900s、确认后 DEL、Redis 挂了 fail-closed）；`/chat/stream` 首帧 `meta{runId}` + `POST /chat/cancel`（验签/归属/幂等）真中断并推 `cancelled`、审计写 `intent=cancelled`；前端「取消生成」按钮；**待办沿用 `/erp/dashboard/summary`，不新建 `/erp/workbench/todos`**；真实 `dist/` 已更新 | `scripts/assistant_workbench_test.py` **38/38 全 OK / exit 0**：8002 新进程确认草稿成功（重启不丢）、8003 坏 Redis 503、取消事件 `meta→step_start→cancelled` 无 done、401/403/幂等、`dist` 含「取消生成」；`vendor/plus-ui/dist-backup-20261111` 备份存在；spec `M3-01` 标 `done 11/11` |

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
| **三栏工作台** | `views/erp/workbench/index.vue`，接真实 SSE，渲染 6 种产物块；生成中可「取消生成」（`meta.runId` → `/chat/cancel`） | http://localhost → ERP 管理 → 智能工作台 |
| **助理侧设防** | 汇率三层设防 / JWT 验签 + ERP 活跃 / 主数据精确端点 / 草稿与审计归属 / CORS 白名单 / 调试端点默认关闭 | `scripts/assistant_guard_test.py` 38 项全 OK；`docs/sdd/specs/M2-06-助理侧设防/` 标 `done` |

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
| D23 | **红冲权限按 spec §8 收敛**：只保留库中已有的 85/86 两个权限点，撤销 test1/test2 测试角色授权，并把库状态固化进 `data/sql/erp_reverse_menu.sql` | ✅ 2026-11-10 |
| D24 | **回归脚本建单显式传 `currency:'CNY', exchangeRate:1`**：客户档案全是外币，不传就会每张落 USD+rate=1，跑一次回归重新污染数据 | ✅ 2026-11-10 |
| D25 | 汇率必填规则落在**前端**（po/so 页面），本轮不动 Java；后端与助理草稿链路仍可绕过，用 `erp_currency_check.py` 守门，后端设防列入下一轮 | ✅ 2026-11-10 |
| D26 | **调拨是独立单据**（`inv_transfer`，两仓一进一出同一事务），不复用采购入库+销售出库，避免污染对账单金额；不做审批流，过账/红冲只在前端二次确认（关闭需求基线 §5 待决项 3） | ✅ 2026-11-10 |
| D27 | **写操作必须锁单据行**：`post()`/`reverse()` 用 `selectByIdForUpdate` 与库存行锁配合，防止并发重复过账双扣（`erp_transfer_test.py#concurrency` 实测恰好 1 次成功） | ✅ 2026-11-10 |
| D28 | **助理主数据查询一律按主键精确端点**：列表接口的 `supplierId`/`itemId` 过滤实测不生效（返回全表首行），禁止用 `list?...Id=` 再取 `rows[0]` | ✅ 2026-11-11 |
| D29 | **外币汇率口径三处统一**：最终币种非 CNY 时必须显式传汇率且 `>0`、`≠1`；CNY 缺省按 1。后端 `ErpRateRule` / 助理 `normalize_rate()` / 守门脚本同一口径；`lastRate` 只作参考不自动采用 | ✅ 2026-11-11 |
| D30 | **助理鉴权双层**：本地 HS256 验签（零成本挡伪造）+ ERP 活跃校验（Sa-Token JWT 无 `exp`，挡过期/踢下线），结果缓存 30 秒；ERP 不可用时 fail-closed | ✅ 2026-11-11 |
| D31 | **调试端点默认不存在**：`/debug/tool/{name}` 仅 `ENABLE_DEBUG_TOOLS=1` 时开放且强制验签；不新增权限点（D21 单人自用） | ✅ 2026-11-11 |
| D32 | **草稿只存 Redis，不做内存双写**：`erp-ai:draft:<token>` + SETEX，确认后 DEL；Redis 不可用 fail-closed（503/明确报错），禁止静默降级 | ✅ 2026-11-11 |
| D33 | **取消生成 = runId 注册表 + 先推事件再 cancel**：`/chat/cancel` 验签+归属+幂等；只做单实例，不做 Redis pub/sub；取消审计写 `intent=cancelled`、不写 reply | ✅ 2026-11-11 |
| D34 | **待办不新建 `/erp/workbench/todos`**：现有 `/erp/dashboard/summary` 已够用，台账早期描述属重复开发，已修正 | ✅ 2026-11-11 |
| D35 | **相关性闸门用「命中词元数」而非绝对分数**：实测库外题 3.9 分高于合法题 2.13，覆盖率也重叠（A2=F2=0.20）；改按不同 2-gram 命中数 <2 判 weak，**只标记不丢结果**（recall@5 保持 100%） | ✅ 2026-11-11 |
| D36 | **评测只测检索层，端到端归 P0-6**：mock 是固定链路，硬算工具选择准确率属虚标；E 类 7 题显式 SKIP 并打原因，Key 到位后在同一题库补测 | ✅ 2026-11-11 |
| D37 | **`llm=mock` 时端到端脚本直接拒绝运行**（`eval_e2e.py` 读 `/health` 判闸门，EXIT=1）：7 题在 mock 下必然全过（mock 只调 `search_docs`），不设闸门就是又一个永远绿的假门槛 | ✅ 2026-11-11 |
| D38 | **Key 只走环境变量，不创建 `.env`**：`config.py` 加可选 `load_dotenv`（缺包/缺文件静默、不覆盖已有变量），`.gitignore` 忽略 `.env*` 并放行模板；换机器用 `.env.example` 复制，本机仍临时注入 | ✅ 2026-11-11 |
| D39 | **主数据「编号」一律先当主键 ID 解析**：实测 `supplierName=3000001`、`itemCode=1000001` 都返回 0 行（只匹配名称/编码），而用户和模型口中给的编号是主键 ID。新增 `_resolve_supplier`/`_resolve_item`：纯数字先走 `/erp/{supplier,item}/{id}` 精确端点，失败再退回列表模糊 | ✅ 2026-11-11 |
| D40 | **指标必须与库交叉验证，不能只验「工具选对」**：E4 第一版判 ✅ 但数字是错的（`purchase_amount` 收 `period` 却从不过滤）；`overdue_orders` 过滤 `status=2`（部分入库）且 `"" < today` 恒真，一度返回 0/74 单（真值 4）。修后新增 `assistant_tool_contract_test.py` 16 项与 MySQL 逐项对齐，并入回归（52/52） | ✅ 2026-11-11 |
| D41 | **判分器本身也要被测，数字必须独立成数**：`str(4) in reply` 会把「账期 45 天」判成命中「4 单」，属于**假绿**；新增 `num_hit()`（前后不紧邻数字/小数点/逗号，且容忍 `1.86 万元` 写法）+ `eval_grader_test.py` **23 项**离线自测（含「真值取不到必须判失败，不许跳过」）。另发现第 4 个工具 bug：**默认分页 20 条**导致 4 张逾期单一张都不在样本内（详见基线 §3.5），已用 `overdue_only` 全量扫描 + `truncated/note` 透明化 + `statusLabel` 中文化修复 | ✅ 2026-11-11 |
| D42 | **工具要交「口径算好的数」，不要把原始行丢给模型自己算**：`query_stock` 原来只回多仓原始行（`qty` 还是字符串），模型要么自己加、要么只报某一行，而账面 2763 / 锁定 70 / **可用 2693** 是三个数；现直接算 `qtyTotal/lockedTotal/availableTotal` + `byWarehouse`，提示词与判分同步（账面或可用任一对即可）。另 `query_order_detail` 的 `orderNo` 是模糊匹配，`PO2026` 会命中任意一张且零提示 → 加 `matchedBy=exact/fuzzy` + 候选清单 + 前端提示。契约测试 **41/41**、判分器 **26/26**、`assistant_workbench_test.py` **39/39**（含 5 个子脚本），见基线 §3.6 | ✅ 2026-11-11 |
| D43 | **四仓分模块提交 + 本地四进程启动顺序固化**：主仓 4 个提交（db / assistant / test / docs），RuoYi 1 个、plus-ui 1 个；plus-ui `.gitignore` 补 `dist-new/`、`dist-old-*/`（原来只忽略 `dist/`，`git add -A` 会把 15.8M 构建产物带进仓）。启动顺序 Redis 6379 → 后端 8080（`--api-decrypt=false --captcha=false`）→ 助理 8000（`ENABLE_DEBUG_TOOLS=1`）+ **8001（不带）** → 前端 80；实测经 80 的 `/dev-api` 代理登录 8080 返回 200 | ✅ 2026-11-20 |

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
| **助理审计写入炸掉 SSE** | 多工具查询时 `ai_audit_log.intent/tool_name` 超长（varchar 32/64），审计报 DataError，**流在发完引用块后中断、前端收不到 done** | 两列扩到 255（`data/sql/alter_audit_len.sql`），并给 `_write_audit` 加 try/except——审计失败不再影响回答 |`n| **8081 登录 500** | 自写的 dist 反代只转发白名单头，丢了 `User-Agent`；RuoYi 登录用 hutool 解析 UA，null 直接 NPE → 「发生未知异常」 | 反代改为除逐跳头外全透传，并兜底默认 UA（`scripts/serve_dist.py` 已修） |
| **PowerShell 脚本跑不了** | 无 BOM 的 UTF-8 脚本在 PS 5.1 下中文注释导致解析失败；且默认执行策略禁止运行 | 已给所有 `.ps1` 加 BOM；运行用 `powershell -ExecutionPolicy Bypass -File xxx.ps1`，或先 `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| RuoYi 登录对 UA 敏感 | 缺 `User-Agent` 头时 `/auth/login` 抛 NPE 返回 500 | 任何脚本/反代调登录接口都要带 UA（浏览器天然有，不受影响） |
| **手写菜单导致白屏** | 直接 INSERT `sys_menu` 时把 `is_frame`/`is_cache` 写成 `1`/`0`（应为 `'N'`/`'Y'`），服务端就不会给一级目录补 `/`，路由 path 变成 `erp`，Vue Router 加顶级相对路径直接抛错 → **登录后白屏，控制台只有 VUE_ROUTER_R0010/R0011** | 菜单 SQL 里 `is_frame='N'`、`is_cache='Y'`；一级目录 `path` 不带 `/`，让服务端补 |
| **AC-13 报 status=-1** | `assistant_workbench_test.py` 跑 guard 子脚本时，AC-13「调试端点默认关闭返回 404」依赖 **8001 实例**；机器重启后只起 8000 就会 FAIL，看着像代码坏了 | 起两个助理：8000 带 `ENABLE_DEBUG_TOOLS=1`，8001 不带；已写进 `assistant_workbench_test.py` 的文件头前置 |
| **页面只能单根节点** | 往页面模板末尾加组件，报 `存在多个根节点: <div> <DocPrint>`，页面 500 | RuoYi 用 `<transition>` 包裹路由组件，模板必须**只有一个根元素**；新组件要放进根 `<div>` 内部 |
| **打印时单据被隐藏** | `@media print` 里对 `.el-overlay-dialog` 用了 `display:none`，结果单据本身也没了 | 祖先元素只能用 `visibility:hidden`（子元素可覆盖回 visible），并重置 overlay/dialog 为 `position:static` |
| **后端端口被环境变量覆盖** | 本机注入 `SERVER__PORT=60211`，Spring Boot 把 8080 覆盖成 60211，而该端口已被别的服务占用 → `Port 60211 was already in use` | 启动显式带 `--server.port=8080` 或 `unset SERVER__PORT`；`deploy/rebuild-backend.ps1` 没带该参数，在此环境下会启动失败 |
| **验收脚本被 HTTP 代理拦截** | 环境有 `http_proxy=127.0.0.1:60227`，urllib 请求本机 8080 也走代理 | 运行前 `env -u http_proxy -u HTTP_PROXY -u https_proxy -u HTTPS_PROXY python scripts/xxx.py` |
| **测试脚本用错 Python，子实例静默起不来** | `assistant_workbench_test.py` 会自起 8002/8003 两个子实例，用的是 `sys.executable`。用工作区自带 Python 3.13.14 跑时，`assistant/libs` 里的 `pydantic_core` 是给 dsh Python 编的 → 子进程 import 就崩，表现为「前置：8002 实例启动 FAIL」+ 一连串 404/拒绝连接，**看着像代码坏了，其实跑错解释器** | 统一用服务同款解释器：`C:\Users\zhanghan\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe`（`run.ps1` / `llm_eval.ps1` 里的 `$py` 就是它）；另注意跑之前 8000 实例要带 `ENABLE_DEBUG_TOOLS=1`，否则 `/debug/tool` 一律 404 |
| **库里有权限、脚本里没有** | 红冲权限 85/86 于 10-31 手工入库且误授测试角色，SQL 脚本无记录 → 本轮重复新建 91/92，AC-8 验不过 | 已清理重复项并按 spec 收敛；`data/sql/erp_reverse_menu.sql` 固化。属 P0-2「数据库迁移无版本化」的具体案例 |
| **pnpm build:prod 被安全删除保护拦截** | Vite 清空 `dist/assets` 时一次删 387 个文件，超过环境阈值 → `SAFE_DELETE_BULK_CONFIRM_REQUIRED`（不是代码错） | 构建到**全新的空目录**：`pnpm exec vite build --mode production --outDir dist-<版本>`，成功后用 `mv`（改名，不是删除）交换成 `dist`；旧目录先留着，攒够一次由人工清理。**不要在 dist 上原地重建**，否则会像之前那样 626 文件 / 18M 混着四轮旧产物 |
| **外币单汇率普遍是 1** | `md_customer` 5 个客户全是 USD/EUR/GBP，`SalesOrderService` 按档案带出币种且 `exchangeRate` 缺省 1；`so/index.vue` 原本连汇率输入框都没有 → 18 张销售单全 USD+rate=1（需求基线只记了 5 张，实测 18 张） | 前端补币种/汇率字段并拦截；历史数据用 `fix_exchange_rate.sql` 按 7.12 重算；回归脚本显式传本币 |
| **并发脚本假绿** | `erp_shipment_concurrency_test.py` 固定出库 100，前序回归消耗库存后审核失败 → 静默 `return`，`exit=0` 却一条断言都没跑 | 改为按当前可用量动态取数量 + 前提不满足显式 FAIL + `sys.exit(1)`；修后 6 项全 OK |
| **对账单红冲净额双扣** | 红冲是把同一张单状态 `1→2`，不是新增负单；把该行金额取负 → `+100` 变 `-100`，合计 812 掉到 612（正确应是 712） | 红冲行保留可追溯但金额置 0、所有汇总跳过；spec FR-4 / AC-3 / plan 决策 3 按实测改正，**不靠改断言硬凑** |
| **测试夹具 bigint 溢出** | 无单入库夹具用 `9900000000000000000` 作主键，超过 `bigint` 有符号上限 → MySQL 1264 | 改用 `9000000000000000000 + 时间戳`；夹具在 `finally` 删除，不留残余 |
| **并发脚本依赖人工补库存** | 物料 `1000012` 库存被前序回归耗尽后，动态数量版显式 FAIL「请先补库存」，脚本不可反复运行 | 改为自动走正规采购入库链路补 100（不直接 UPDATE `inv_stock`，否则 `/erp/stock/check` 不为 0），修后 6 项全 OK |

---

## 6. 下一步（按顺序，不要跳）

> **2026-11-11 第六轮更新**：M2-1 红冲、M2-2 批量粘贴、M2-3 双币、M2-4 对账单、M2-5 调拨、
> **M2-04 无单收发货**、**M2-06 助理侧设防**、**M3-01 工作台闭环** 均已完成
> （验证见 §3.1 与 [落地差距清单 §9/§10/§11](docs/落地差距清单.md)）。
> P0 开发项只剩 **P0-6 真实 LLM 联调**（需 DeepSeek API Key），之后是 M3-4 评测集与对照实验；
> 待办沿用 `/erp/dashboard/summary`，不新建 `/erp/workbench/todos`。
> 用户明确要求**先把功能完全落地，再写开题报告**；但 12-01 是外部硬节点，学院截止日仍需单独确认。
> 完整清单与状态见 [docs/落地差距清单.md](docs/落地差距清单.md)。

### Sprint 1 · 主链闭环（P0）— ✅ 已完成（12/12，2026-11-10 核对）

> 原表停在「5/12 进行中」，与 §1、§3.1 的完成记录自相矛盾。本轮按 §3.1 实测记录与七组回归结果逐条校正。

详见 [docs/plans/S1-销售订单与出库.md](docs/plans/S1-销售订单与出库.md)

| # | 任务 | 状态 | 说明 |
|---|---|---|---|
| 1 | `so_schema.sql`：4 张表 + 2 个视图 + 流水加列 | ✅ | `data/schema/so_schema.sql` |
| 2 | `InvStockService` 加 `reserve` / `release` / `shipOut` | ✅ | 锁定与物理库存分开记流水 |
| 3 | 客户主数据 CRUD（代码生成器） | ✅ | 5 条种子客户，菜单已挂 |
| 4 | 实体 / 枚举 / Mapper（SoOrder、SoOrderItem、SoShipment、SoShipmentItem） | ✅ | 77 个源文件编译通过 |
| 5 | `SalesOrderService`：create / audit / close / query | ✅ | 审核即占库存，关闭即释放 |
| 6 | `SalesShipmentService`：create / post | ✅ | `erp_shipment_test.py` 17 项 OK |
| 7 | Controller + 权限菜单 | ✅ | 销售订单、出库单 Controller 与菜单齐备 |
| 8 | 前端销售订单页面 | ✅ | `views/erp/so/`、`views/erp/shipment/` |
| 9 | 端到端脚本 | ✅ | `erp_so_test.py` + `erp_shipment_test.py` |
| 10 | 并发：两单抢同一订单行 | ✅ | `erp_shipment_concurrency_test.py` 6 项 OK |
| 11 | 数据权限 | ✅ | `so_order` 已加（列表 + 详情） |
| 12 | 回归：采购链路 + 库存对账 | ✅ | 2026-11-10 七组回归全绿，`/erp/stock/check` = 0 |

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
- ✅ **原列的 3 个后端能力已全部收口（2026-11-11 M3-01）**：
  1. 草稿持久化到 Redis —— `assistant/app/draft_store.py`（SETEX 900s，fail-closed）
  2. 待办聚合 —— **不新建** `/erp/workbench/todos`，沿用 `GET /erp/dashboard/summary`（见 D34）
  3. 取消生成 —— 服务端 `POST /chat/cancel` + 首帧 `meta{runId}`，真中断并推 `cancelled`
- 已知不足：「最近对象」没持久化，刷新即丢（低优先级）；左栏待办已接真实 summary，不再是占位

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
| [docs/design/M2-04-无单收发货.md](docs/design/M2-04-无单收发货.md) | **无单收发货设计（方案 B；D1/D2 已于 2026-11-11 定案并落地）** |
| [docs/sdd/README.md](docs/sdd/README.md) | **SDD 开发规范：三层产物、状态机、五条硬规则** |
| [docs/sdd/specs/M2-03-单据红冲/](docs/sdd/specs/M2-03-单据红冲/) | **SDD 样板：红冲的 spec / plan / tasks** |
| [docs/sdd/specs/M2-05-库存调拨/](docs/sdd/specs/M2-05-库存调拨/) | **库存调拨 spec / plan / tasks（done 12/12）+ 验收脚本 `scripts/erp_transfer_test.py`** |
| [docs/sdd/specs/M2-04-无单收发货/](docs/sdd/specs/M2-04-无单收发货/) | **无单收发货 spec / plan / tasks（done 12/12）+ 验收脚本 `scripts/erp_unordered_test.py`** |
| [docs/sdd/specs/M2-06-助理侧设防/](docs/sdd/specs/M2-06-助理侧设防/) | **助理侧设防 spec / plan / tasks（done）+ 验收脚本 `scripts/assistant_guard_test.py`（含实测证据与 5 项设计决策）** |
| [docs/sdd/specs/M3-01-工作台闭环/](docs/sdd/specs/M3-01-工作台闭环/) | **工作台闭环 spec / plan / tasks（done 11/11）+ 验收脚本 `scripts/assistant_workbench_test.py`（Redis 草稿 / 取消生成 / dist 更新）** |
| [docs/落地差距清单.md](docs/落地差距清单.md) | **防重复开发台账：每次开工前先读，P0/P1 状态 + 下一轮顺序** |
| [assistant/README.md](assistant/README.md) | 助理服务接口与产物块 |
