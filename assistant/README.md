# 智能助理服务

> Python FastAPI + DeepSeek。通过 HTTP 调用 RuoYi 的 ERP 接口，**透传用户 token**，不持有超管权限。

## 目录

```
assistant/
├── run.ps1              启动脚本（含依赖路径说明）
├── requirements.txt
├── .env.example
└── app/
    ├── config.py        环境变量配置
    ├── db.py            MySQL 访问
    ├── rag.py           检索层（接口 + MySQL ngram 实现）
    ├── tools.py         8 个工具：JSON Schema + 实现
    ├── llm.py           DeepSeek 客户端 + mock 模式
    ├── agent.py         Agent Loop + 产物块组装
    ├── audit.py         ai_audit_log 落库
    └── main.py          FastAPI 路由
```

## 启动

```powershell
cd erp-ai\assistant
$env:DEEPSEEK_API_KEY = "sk-..."   # 不配则走 mock 模式
.\run.ps1
```

打开 http://127.0.0.1:8000/docs 可以直接调接口。

## 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/health` | DB / ERP / LLM 三项状态 |
| GET | `/tools` | 工具清单（OpenAI function calling 格式） |
| POST | `/chat` | 问题 → 工具链 → 回复 + 产物块，并写审计 |
| POST | `/draft/confirm` | 确认草稿 → 调 ERP 建单 |
| GET | `/audit/{session_id}` | 查某会话审计 |

### /chat 请求

```json
{
  "sessionId": "s1",
  "question": "逾期交货合同怎么约定的？",
  "token": "<RuoYi 登录后拿到的 access_token>",
  "history": []
}
```

### /chat 响应

```json
{
  "sessionId": "s1",
  "reply": "……",
  "blocks": [
    {"type": "citation_list", "items": [{"docTitle": "采购管理制度", "clauseNo": "第三章 第十二条", "snippet": "……"}]}
  ],
  "trace": {"tools": [{"name": "search_docs", "status": "ok", "ms": 12}], "latencyMs": 890, "mock": true},
  "auditId": 1761...
}
```

## 产物块类型（当前已实现）

| type | 用途 |
|---|---|
| `citation_list` | 检索命中的多个条款，可点击溯源 |
| `citation` | 单条条款原文 |
| `table` | 订单/库存等结构化结果 |
| `kpi` | 指标卡、供应商档案、订单摘要 |
| `draft` | 采购草稿 + confirmToken |
| `text` | 兜底提示 |

> 完整协议等设计稿回来后按 P2 对齐，当前是**最小可渲染集合**。

## Mock 模式

没有配置 `DEEPSEEK_API_KEY` 时，`llm.py` 会走一条固定链路（调 `search_docs`），
用于验证「检索 → 产物块 → 审计」整条骨架。配置 Key 后自动切到真实模型。

## 已知限制

- 草稿存在进程内存里，重启即失效（后续迁到 Redis）
- `get_kpi` 只支持两个指标，且靠接口聚合（遵守数据权限，不直连库）
- 审计只记不查权限，越权由 ERP 侧返回 401/403
- 检索目前只有 ngram 全文，没有向量；接口已抽象，换实现不影响 Agent
