# 跨境 ERP + 智能助理

> **进度、决策、下一步统一看 [PROGRESS.md](PROGRESS.md)** —— 那是唯一事实来源。
> 本文件只回答"这是什么、怎么跑起来、文档在哪"。

---

## 这是什么

一套自己长期使用的**跨境 ERP**，外加挂在它上面的**业务员智能工作台**。
同时也是本科毕业设计《基于 RAG 与大语言模型的 ERP 智能助理设计与实现》的工程实现。

- **ERP 部分**：采购、入库、销售、出库、库存、调拨与对账，Java / RuoYi-Vue-Plus 6.X
- **智能部分**：文档 RAG + 业务数据查询 + 受控操作，Python / FastAPI / DeepSeek

定位：**单据流完整、库存算得准、能算清一单赚多少钱**的轻 ERP，不做工厂那套（MRP/总账/平台 API 对接）。

---

## 目录

```
bysj/
├── PROGRESS.md                ★ 进度总账（先看这个）
├── vendor/
│   ├── RuoYi-Vue-Plus/        后端基座（6.X 分支，JDK 21 / Spring Boot 4.1.1）
│   └── plus-ui/               前端（6.X-Vue）
├── assistant/                 智能助理服务（Python FastAPI）
├── data/
│   ├── schema/                erp_schema.sql / kb_schema.sql
│   └── sql/                   种子数据、菜单权限
├── deploy/                    启动脚本
└── docs/                      环境、模块、权限、调研、Sprint 任务卡
```

业务代码在 `vendor/RuoYi-Vue-Plus/ruoyi-modules/ruoyi-erp/`（包名 `org.dromara.erp`）。

---

## 快速启动

首次安装依次准备 MySQL 8、Redis、JDK 21、Node.js 24、pnpm 11 和 Python 3.12。数据库连接与签名参数见 [环境搭建](docs/01-环境搭建.md)。

1. 在仓库根目录安装 `assistant/requirements.txt`，执行 `python deploy/init_db.py --demo` 创建演示库。已有发布版数据库执行 `python deploy/init_db.py --upgrade`。
2. 在 `vendor/RuoYi-Vue-Plus` 运行 `sh mvnw -pl ruoyi-admin -am package -DskipTests`。本地演示用 `java -jar ruoyi-admin/target/ruoyi-admin.jar --server.address=127.0.0.1 --api-decrypt.enabled=false --captcha.enable=false`。
3. 在 `vendor/plus-ui` 复制 `.env.example` 为 `.env`，执行 `pnpm install --frozen-lockfile` 和 `pnpm build:prod`。回到仓库根目录执行 `python scripts/serve_dist.py`，在本机打开 `http://127.0.0.1:8081`。
4. 从 `assistant` 启动助理 `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`。填入后端使用的同一套数据库、Redis 和签名参数。未配置模型 Key 时使用模拟回答。

Windows 可用 `mvnw.cmd`，也可以通过 [后端启动脚本](deploy/start-backend.ps1) 和 [助理启动脚本](assistant/run.ps1) 启动。演示库登录和升级细节见 [环境搭建](docs/01-环境搭建.md)。

---

## 已实现（一句话版）

- 10 张业务表 + 采购单据链 + 库存流水与对账 + 三个核心事务 + 行级数据权限
- 主数据维护、业务单据和只读库存余额页面
- 知识库 ngram 全文检索 + 8 个 Agent 工具 + 草稿确认闭环 + 审计

细节与验证方式见 [PROGRESS.md](PROGRESS.md) §3。

---

## 自测脚本

```powershell
python scripts\erp_e2e_test.py            # 采购主流程 13 项
python scripts\check_crud_api.py          # 4 个 CRUD 接口
python scripts\erp_permission_test.py     # 采购订单数据权限
python scripts\erp_receipt_perm_test.py   # 入库单数据权限
python scripts\erp_concurrency_test.py    # 并发过账
python scripts\erp_reverse_test.py        # 单据红冲 39 项（AC-1~12，含无单 AC-10）
python scripts\erp_permission_test.py     # 数据权限 + 红冲权限 AC-8
python scripts\erp_currency_check.py      # 双币口径守门 8 项（含真实 API 抽样）
python scripts\erp_statement_test.py     # 供应商对账单 20 项（AC-1~10，含导出/权限/DB 交叉验证）
python scripts\erp_transfer_test.py      # 库存调拨 44 项（AC-1~10，含并发行锁/事务回滚/对账 0/导出/权限）
python scripts\erp_unordered_test.py     # 无单收发货 44 项（AC-1~11，含草稿合并/订单零变化/并发/403/对账 0）
python scripts\erp_currency_check.py     # 双币守门：外币 rate=1 残留 + 金额口径
python scripts\assistant_smoke_test.py    # 助理链路（需服务在跑）
python scripts\assistant_draft_test.py    # 草稿→确认→落库
python scripts\assistant_sse_test.py      # SSE 事件序列
python scripts\assistant_guard_test.py    # 助理侧设防 38 项（AC-1~15，需 8000 开调试端点 + 8001 默认关闭）
python scripts\assistant_guard_test.py --with-regression   # 同上 + 12 组既有回归，共 50 项
python scripts\assistant_workbench_test.py                 # 工作台闭环 38 项（Redis 草稿/取消生成/dist，自起 8002/8003）
python scripts\assistant_workbench_test.py --with-regression  # 同上 + 13 组回归，共 51 项
```

> 助理侧脚本使用已安装依赖的 Python **3.12**；`assistant_guard_test.py` 前置需要两个助理实例：
> 8000 用 `ENABLE_DEBUG_TOOLS=1` 启动、8001 用默认配置（验证调试端点默认关闭）。
>
> 本机有 HTTP 代理时，验收脚本要绕开：
> `env -u http_proxy -u HTTP_PROXY -u https_proxy -u HTTPS_PROXY python scripts\xxx.py`
> （`erp_currency_check.py` 内部已禁用代理，可直接跑。）

单元测试：

```powershell
cd vendor\RuoYi-Vue-Plus
.\mvnw.cmd -pl ruoyi-modules/ruoyi-erp test

cd ..\plus-ui
pnpm exec vitest run src\utils\__tests__\erpPaste.test.ts   # 批量粘贴解析
```

---

## 文档

| 文件 | 内容 |
|---|---|
| [PROGRESS.md](PROGRESS.md) | **进度、决策、坑、下一步** |
| [docs/落地差距清单.md](docs/落地差距清单.md) | **完整落地缺口台账（含完成状态，防重复开发）** |
| [docs/论文对照实验.md](docs/论文对照实验.md) | 三组真实模型对照、逐题结果和复跑方法 |
| [docs/答辩演示.md](docs/答辩演示.md) | 六分钟演示流程、截图及备用入口 |
| [docs/01-环境搭建.md](docs/01-环境搭建.md) | 环境与启动（含实际生效配置） |
| [docs/03-业务模块说明.md](docs/03-业务模块说明.md) | 表、状态机、事务、接口 |
| [docs/04-代码生成与前端页面.md](docs/04-代码生成与前端页面.md) | 早期页面生成记录、采购订单页面 |
| [docs/05-权限与测试.md](docs/05-权限与测试.md) | 数据权限、单测、并发 |
| [docs/06-智能助理骨架与交接单.md](docs/06-智能助理骨架与交接单.md) | 助理现状 + 设计交接单 |
| [docs/RAG评测基线-2026-11-11.md](docs/RAG评测基线-2026-11-11.md) | **30 题评测集基线数字 + 相关性闸门实测（hit@1 88.9%）** |
| [docs/sdd/specs/M3-02-RAG评测集/](docs/sdd/specs/M3-02-RAG评测集/spec.md) | 评测集 spec / plan / tasks（done 9/9）+ `scripts/eval_rag.py` |
| [docs/sdd/specs/M3-03-真实LLM联调/](docs/sdd/specs/M3-03-真实LLM联调/spec.md) | 真实联调 spec + `scripts/eval_e2e.py` |
| [docs/LLM联调基线-2026-11-11.md](docs/LLM联调基线-2026-11-11.md) | **真机第一版 2/7 + 3 个工具层 bug 根因与修复** |
| [docs/07-ERP功能对标与建设优先级.md](docs/07-ERP功能对标与建设优先级.md) | 市面调研 + 差距表 |
| [docs/plans/S1-销售订单与出库.md](docs/plans/S1-销售订单与出库.md) | 下一阶段任务卡 |
| [assistant/README.md](assistant/README.md) | 助理接口与产物块 |

---

## 技术选型备忘

| 项 | 选择 | 理由 |
|---|---|---|
| 底座 | RuoYi-Vue-Plus 6.X | 权限/代码生成/工程结构成熟；评委认识 |
| 版本 | 6.0.0（JDK 21 / Spring Boot 4.1.1） | 主线；自带 Spring AI 依赖与 AI 编码规范 |
| 助理 | Python + FastAPI | AI 生态在 Python；与 Java 通过 HTTP + token 透传解耦 |
| 检索 | MySQL 8 ngram | 零额外基础设施，中文可用；接口已抽象，可换向量实现 |
| 模型 | DeepSeek API | 便宜、中文好；无 Key 时走 mock 模式 |
