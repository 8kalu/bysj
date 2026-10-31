"""FastAPI 入口。

路由：
  GET  /health          健康检查（DB + ERP + LLM 状态）
  GET  /tools           工具清单（调试用）
  POST /chat            主入口：问题 → 工具链 → 回复 + 产物块
  POST /draft/confirm   确认草稿 → 落库（透传用户 token 调 ERP 接口）
  GET  /audit/{session} 查询某会话的审计记录
"""
from __future__ import annotations

import asyncio
import base64
import json
import time

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from . import agent, audit, config, db, tools
from .tools import ToolContext, ToolError

app = FastAPI(title="ERP 智能助理", version="0.1.0")

# 本地前后端分离（前端 80，助理 8000），开发期放开跨域
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------- 模型

class ChatRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    question: str
    token: str
    session_id: str = Field("", alias="sessionId")
    history: list[dict] = Field(default_factory=list)


class ConfirmRequest(BaseModel):
    token: str
    draft_token: str = Field(alias="draftToken")


# ---------------------------------------------------------------- 工具方法

def decode_user(token: str) -> tuple[int | None, int | None]:
    """从 RuoYi 的 JWT 里解出 userId / deptId（仅用于审计展示，不做鉴权）。"""
    try:
        payload = token.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        data = json.loads(base64.urlsafe_b64decode(payload))
        return int(data.get("userId") or 0) or None, int(data.get("deptId") or 0) or None
    except Exception:  # noqa: BLE001
        return None, None


def new_session_id() -> str:
    return f"s{int(time.time() * 1000)}"


def _sse(event: dict) -> str:
    """SSE 帧格式。事件体统一走 data 字段，前端只需解析 JSON。"""
    return "data: " + json.dumps(event, ensure_ascii=False, default=str) + "\n\n"


def _write_audit(session_id: str, question: str, user_id, dept_id, outcome: dict) -> int:
    trace = outcome["trace"]
    return audit.write(
        session_id=session_id,
        user_id=user_id,
        dept_id=dept_id,
        question=question,
        intent=",".join(t["name"] for t in trace["tools"]) or "chat",
        tool_trace=trace["tools"],
        blocks=outcome["blocks"],
        answer=outcome["reply"],
        latency_ms=trace["latencyMs"],
        token_in=trace["promptTokens"],
        token_out=trace["completionTokens"],
    )


# ---------------------------------------------------------------- 路由

@app.get("/health")
async def health() -> dict:
    result = {"service": "ok", "db": "unknown", "erp": "unknown", "llm": "mock"}
    try:
        row = db.query("select count(*) as c from kb_chunk")
        result["db"] = f"ok ({row[0]['c']} chunks)"
    except Exception as exc:  # noqa: BLE001
        result["db"] = f"error: {exc}"
    try:
        async with httpx.AsyncClient(base_url=config.ERP_BASE_URL, timeout=5) as client:
            resp = await client.get("/")
        result["erp"] = f"ok ({resp.status_code})"
    except Exception as exc:  # noqa: BLE001
        result["erp"] = f"error: {exc}"
    result["llm"] = "deepseek" if config.llm_enabled() else "mock（未配置 DEEPSEEK_API_KEY）"
    return result


@app.get("/tools")
async def list_tools() -> dict:
    return {"tools": tools.schemas()}


@app.post("/chat")
async def chat(req: ChatRequest) -> dict:
    if not req.question.strip():
        raise HTTPException(status_code=400, detail="question 不能为空")

    session_id = req.session_id or new_session_id()
    user_id, dept_id = decode_user(req.token)
    ctx = ToolContext(token=req.token, user_id=user_id, session_id=session_id)

    outcome = await agent.run(session_id, req.question.strip(), ctx, req.history)
    audit_id = _write_audit(session_id, req.question, user_id, dept_id, outcome)
    outcome["auditId"] = audit_id
    return outcome


@app.post("/chat/stream")
async def chat_stream(req: ChatRequest) -> StreamingResponse:
    """SSE 版对话：边执行边推送工具进度与产物块。

    事件类型：
      step_start  {"type","tool","args"}
      step_end    {"type","tool","status","ms"}
      block       {"type","block":{...}}
      done        {"type","reply","blocks","trace","sessionId","auditId"}
      error       {"type","message"}
    """
    if not req.question.strip():
        raise HTTPException(status_code=400, detail="question 不能为空")

    session_id = req.session_id or new_session_id()
    user_id, dept_id = decode_user(req.token)
    ctx = ToolContext(token=req.token, user_id=user_id, session_id=session_id)
    question = req.question.strip()

    queue: asyncio.Queue = asyncio.Queue()
    end_marker = {"type": "__end__"}

    async def emit(event: dict) -> None:
        await queue.put(event)

    async def runner() -> dict:
        try:
            return await agent.run(session_id, question, ctx, req.history, emit=emit)
        finally:
            await queue.put(end_marker)

    async def generator():
        task = asyncio.create_task(runner())
        try:
            while True:
                event = await queue.get()
                if event is end_marker:
                    break
                yield _sse(event)

            try:
                outcome = await task
            except Exception as exc:  # noqa: BLE001
                yield _sse({"type": "error", "message": f"执行失败：{exc}"})
                return

            audit_id = _write_audit(session_id, question, user_id, dept_id, outcome)
            yield _sse({
                "type": "done",
                "sessionId": session_id,
                "auditId": audit_id,
                "reply": outcome["reply"],
                "blocks": outcome["blocks"],
                "trace": outcome["trace"],
            })
        finally:
            if not task.done():
                task.cancel()

    return StreamingResponse(
        generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post("/draft/confirm")
async def confirm(req: ConfirmRequest) -> dict:
    draft = tools.take_draft(req.draft_token)
    if not draft:
        raise HTTPException(status_code=404, detail="草稿不存在或已过期")
    if draft.get("expires_in") and time.time() - draft["created_at"] > draft["expires_in"]:
        tools.drop_draft(req.draft_token)
        raise HTTPException(status_code=410, detail="草稿已过期，请重新生成")

    payload = {
        "supplierId": draft["supplierId"],
        "orderDate": draft["orderDate"],
        "expectDate": draft.get("expectDate"),
        "currency": draft["currency"],
        "exchangeRate": 1,
        "remark": "由智能助理生成（已人工确认）",
        "items": [
            {"itemId": i["itemId"], "qty": i["qty"], "price": i["price"]}
            for i in draft["items"]
        ],
    }
    headers = {"Authorization": f"Bearer {req.token}", "clientid": config.ERP_CLIENT_ID}
    async with httpx.AsyncClient(base_url=config.ERP_BASE_URL, timeout=20) as client:
        resp = await client.post("/erp/po", json=payload, headers=headers)
    body = resp.json()
    if body.get("code") != 200:
        raise ToolError(body.get("msg") or "落库失败")

    tools.drop_draft(req.draft_token)
    return {"orderId": body.get("data"), "message": "采购订单已创建（草稿状态）"}


@app.get("/audit/{session_id}")
async def list_audit(session_id: str) -> dict:
    rows = db.query(
        """select id, session_id, user_id, question, intent, tool_name, latency_ms,
                  token_in, token_out, is_denied, create_time
           from ai_audit_log where session_id = %s order by create_time desc limit 50""",
        (session_id,),
    )
    return {"rows": rows}


class ToolCallRequest(BaseModel):
    token: str
    args: dict = Field(default_factory=dict)


@app.post("/debug/tool/{name}")
async def debug_tool(name: str, req: ToolCallRequest) -> dict:
    """调试用：直接调用单个工具（绕过模型），便于联调和演示。"""
    ctx = ToolContext(token=req.token, user_id=decode_user(req.token)[0], session_id="debug")
    try:
        return {"ok": True, "result": await tools.dispatch(name, req.args, ctx)}
    except ToolError as exc:
        return {"ok": False, "error": str(exc)}

