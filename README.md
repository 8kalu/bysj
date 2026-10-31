# 跨境 ERP + 智能助理

> **进度、决策、下一步统一看 [PROGRESS.md](PROGRESS.md)** —— 那是唯一事实来源。
> 本文件只回答"这是什么、怎么跑起来、文档在哪"。

---

## 这是什么

一套自己长期使用的**跨境 ERP**，外加挂在它上面的**业务员智能工作台**。
同时也是本科毕业设计《基于 RAG 与大语言模型的 ERP 智能助理设计与实现》的工程实现。

- **ERP 部分**：采购 → 入库 → 库存 → （Sprint 1 补销售与出库），Java / RuoYi-Vue-Plus 6.X
- **智能部分**：文档 RAG + 业务数据查询 + 受控操作，Python / FastAPI / DeepSeek

定位：**单据流完整、库存算得准、能算清一单赚多少钱**的轻 ERP，不做工厂那套（MRP/总账/平台 API 对接）。

---

## 目录

```
erp-ai/
├── PROGRESS.md                ★ 进度总账（先看这个）
├── vendor/
│   ├── RuoYi-Vue-Plus/        后端基座（6.X 分支，JDK 21 / Spring Boot 4.1.1）
│   ├── plus-ui/               前端（6.X-Vue）
│   └── pi-coding-agent/       参考用，未二开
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

```powershell
.\deploy\start-redis.ps1        # 1) Redis 6379
.\deploy\start-backend.ps1      # 2) 后端 8080
.\deploy\start-frontend.ps1     # 3) 前端 80
cd assistant; .\run.ps1         # 4) 助理 8000（可选）
```

| 入口 | 地址 | 账号 |
|---|---|---|
| 管理界面（开发） | http://localhost | `admin` / `admin123` |
| **管理界面（实测，推荐）** | **http://127.0.0.1:8081** | 同上 |
| 后端接口 | http://127.0.0.1:8080 | 同上 |
| 助理 Swagger | http://127.0.0.1:8000/docs | 传 RuoYi token |

> **实测请走 8081**（生产包 + 反代）：Vite dev 首屏要拉 105 个模块 / 23.8 MB，
> 生产包只有 1 个 JS 请求 / 429 KB(gzip)，差几十倍。
> 启动：`python scripts\serve_dist.py`（需先 `pnpm build:prod`）。

数据库 `ry-erp`（`ruoyi` / `ruoyi123`），老库 `ry-vue` 保留未动。

---

## 已实现（一句话版）

- 10 张业务表 + 采购单据链 + 库存流水与对账 + 三个核心事务 + 行级数据权限
- 4 套代码生成 CRUD 页面 + 手写采购订单主子表页面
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
python scripts\assistant_smoke_test.py    # 助理链路（需服务在跑）
python scripts\assistant_draft_test.py    # 草稿→确认→落库
```

单元测试：

```powershell
cd vendor\RuoYi-Vue-Plus
.\mvnw.cmd -pl ruoyi-modules/ruoyi-erp test
```

---

## 文档

| 文件 | 内容 |
|---|---|
| [PROGRESS.md](PROGRESS.md) | **进度、决策、坑、下一步** |
| [docs/01-环境搭建.md](docs/01-环境搭建.md) | 环境与启动（含实际生效配置） |
| [docs/03-业务模块说明.md](docs/03-业务模块说明.md) | 表、状态机、事务、接口 |
| [docs/04-代码生成与前端页面.md](docs/04-代码生成与前端页面.md) | 代码生成器用法、采购订单页面 |
| [docs/05-权限与测试.md](docs/05-权限与测试.md) | 数据权限、单测、并发 |
| [docs/06-智能助理骨架与交接单.md](docs/06-智能助理骨架与交接单.md) | 助理现状 + 设计交接单 |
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

> GitHub 在本机不可达，仓库全部走 Gitee。回退方案：`git checkout v5.6.2` + 前端切 `5.X`。
