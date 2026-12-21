"""FastAPI 入口。

路由：
  GET  /health          健康检查（DB + ERP + LLM 状态）
  GET  /tools           工具清单（调试用，只读 schema）
  POST /chat            主入口：问题 → 工具链 → 回复 + 产物块
  POST /chat/stream     SSE 版对话（首帧 meta 带 runId）
  POST /chat/cancel     主动取消生成（验签 + 归属校验）
  POST /draft/confirm   确认草稿 → 落库（透传用户 token 调 ERP 接口）
  GET  /audit/{session} 查询某会话的审计记录（按用户归属）
  POST /debug/tool/{name} 调试直连工具（默认关闭）

M2-06：所有带 token 的入口统一走 auth.verify_token（HS256 验签 + ERP 活跃校验）。
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import time
import uuid
from decimal import Decimal, ROUND_HALF_UP

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from . import agent, audit, auth, config, db, draft_store, tools
from .tools import ToolContext

logger = logging.getLogger(__name__)

app = FastAPI(title="ERP 智能助理", version="0.1.0")

# 单人自用 + 本机前后端分离：只允许白名单源，不再放开 *
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.ALLOWED_ORIGINS,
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
    # M3-01 验收钩子：仅在 ENABLE_DEBUG_TOOLS=1 时生效，制造可取消窗口
    step_delay_ms: int = Field(0, alias="stepDelayMs")


class CancelRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    token: str
    run_id: str = Field(alias="runId")


class ConfirmRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    token: str
    draft_token: str = Field(alias="draftToken", max_length=128)
    # 确认前可人工改一次汇率；不传则用草稿里的值
    exchange_rate: Decimal | None = Field(None, alias="exchangeRate")


class ToolCallRequest(BaseModel):
    token: str
    args: dict = Field(default_factory=dict)


# ---------------------------------------------------------------- 工具方法

async def require_user(token: str) -> dict:
    """验签 + ERP 活跃校验；失败一律 401，不允许降级为「未登录也能用」。"""
    payload = await auth.verify_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="登录状态无效或已失效，请重新登录")
    return payload


def new_session_id() -> str:
    return f"s{int(time.time() * 1000)}"


# M3-01：进行中的 SSE 生成任务（单实例内有效，run 结束即从字典移除）
# 结构：{runId: {task, queue, userId, sessionId, question, started, cancelled}}
ACTIVE_RUNS: dict[str, dict] = {}
END_MARKER = {"type": "__end__"}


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


def _write_cancel_audit(session_id: str, question: str, user_id, dept_id, started: float) -> int:
    """M3-01：取消也留痕，但不写「没发生过的回答」。"""
    return audit.write(
        session_id=session_id,
        user_id=user_id,
        dept_id=dept_id,
        question=question,
        intent="cancelled",
        tool_trace=[],
        blocks=[],
        answer="",
        latency_ms=int((time.time() - started) * 1000),
        token_in=0,
        token_out=0,
    )


# ---------------------------------------------------------------- 路由

@app.get("/health")
async def health() -> dict:
    result = {"service": "ok", "db": "unknown", "erp": "unknown", "llm": "mock",
              "draftStore": "redis(ok)" if draft_store.ping() else "error"}
    try:
        row = db.query("select count(*) as c from kb_chunk")
        result["db"] = f"ok ({row[0]['c']} chunks)"
    except Exception as exc:  # noqa: BLE001
        result["db"] = f"error: {exc}"
    try:
        async with httpx.AsyncClient(base_url=config.ERP_BASE_URL, timeout=5,
                                     trust_env=False) as client:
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

    payload = await require_user(req.token)
    session_id = req.session_id or new_session_id()
    user_id, dept_id = auth.user_id(payload), auth.dept_id(payload)
    ctx = ToolContext(token=req.token, user_id=user_id, session_id=session_id)

    outcome = await agent.run(session_id, req.question.strip(), ctx, req.history)
    audit_id = _write_audit(session_id, req.question, user_id, dept_id, outcome)
    outcome["auditId"] = audit_id
    return outcome


@app.post("/chat/stream")
async def chat_stream(req: ChatRequest) -> StreamingResponse:
    """SSE 版对话：边执行边推送工具进度与产物块。

    事件类型（M3-01 新增 meta / cancelled）：
      meta        {"type","runId","sessionId"}  ← 首帧，前端拿到 runId 才能取消
      step_start  {"type","tool","args"}
      step_end    {"type","tool","status","ms"}
      block       {"type","block":{...}}
      cancelled   {"type","runId","message"}
      done        {"type","reply","blocks","trace","sessionId","auditId","runId"}
      error       {"type","message"}
    """
    if not req.question.strip():
        raise HTTPException(status_code=400, detail="question 不能为空")

    payload = await require_user(req.token)
    session_id = req.session_id or new_session_id()
    user_id, dept_id = auth.user_id(payload), auth.dept_id(payload)
    ctx = ToolContext(token=req.token, user_id=user_id, session_id=session_id)
    question = req.question.strip()
    run_id = uuid.uuid4().hex
    started = time.time()
    # 生产恒为 0；只有本地 debug 实例 + 显式 stepDelayMs 才制造延迟窗口
    step_delay = (req.step_delay_ms / 1000.0
                  if config.ENABLE_DEBUG_TOOLS and req.step_delay_ms > 0 else 0.0)

    queue: asyncio.Queue = asyncio.Queue()

    async def emit(event: dict) -> None:
        await queue.put(event)

    async def runner() -> dict:
        try:
            return await agent.run(session_id, question, ctx, req.history,
                                   emit=emit, step_delay=step_delay)
        finally:
            # put_nowait：任务被取消时 finally 里的 await 可能再次被中断
            queue.put_nowait(END_MARKER)

    async def generator():
        task = asyncio.create_task(runner())
        ACTIVE_RUNS[run_id] = {
            "task": task, "queue": queue,
            "userId": user_id, "sessionId": session_id,
            "question": question, "started": started, "cancelled": False,
        }
        try:
            yield _sse({"type": "meta", "runId": run_id, "sessionId": session_id})
            while True:
                event = await queue.get()
                if event is END_MARKER:
                    break
                yield _sse(event)

            try:
                outcome = await task
            except asyncio.CancelledError:
                # 服务端真中断：cancelled 事件已由 /chat/cancel 推入队列，这里只补审计
                _write_cancel_audit(session_id, question, user_id, dept_id, started)
                return
            except Exception as exc:  # noqa: BLE001
                yield _sse({"type": "error", "message": f"执行失败：{exc}"})
                return

            try:
                audit_id = _write_audit(session_id, question, user_id, dept_id, outcome)
            except Exception:  # noqa: BLE001
                # 审计写失败不能让用户拿不到回答（曾经因 intent 列超长导致整条 SSE 中断）
                audit_id = None
            yield _sse({
                "type": "done",
                "sessionId": session_id,
                "auditId": audit_id,
                "runId": run_id,
                "reply": outcome["reply"],
                "blocks": outcome["blocks"],
                "trace": outcome["trace"],
            })
        finally:
            ACTIVE_RUNS.pop(run_id, None)
            if not task.done():
                task.cancel()

    return StreamingResponse(
        generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post("/chat/cancel")
async def cancel_run(req: CancelRequest) -> dict:
    """M3-01：主动取消生成。验签 + 归属校验，重复取消幂等。"""
    payload = await require_user(req.token)
    entry = ACTIVE_RUNS.get(req.run_id)
    if not entry or entry["task"].done():
        return {"ok": True, "runId": req.run_id, "status": "finished"}

    caller = auth.user_id(payload)
    if entry["userId"] != caller and not auth.is_admin(payload):
        raise HTTPException(status_code=403, detail="无法取消其他用户的生成任务")

    entry["cancelled"] = True
    # 先推事件再 cancel：保证前端一定收到 cancelled，不依赖被取消任务的 finally
    entry["queue"].put_nowait({
        "type": "cancelled", "runId": req.run_id,
        "message": "已取消生成，未产生回复",
    })
    entry["queue"].put_nowait(END_MARKER)
    entry["task"].cancel()
    return {"ok": True, "runId": req.run_id, "status": "cancelling"}


@app.post("/draft/confirm")
async def confirm(req: ConfirmRequest) -> dict:
    payload = await require_user(req.token)
    user_id = auth.user_id(payload)
    request_id = hashlib.sha256(f"erp:po:draft:{req.draft_token}".encode()).hexdigest()
    headers = {"Authorization": f"Bearer {req.token}", "clientid": config.ERP_CLIENT_ID}

    # Redis 草稿只用于初次落库。清理后仍可查询 ERP 持久化的确认结果。
    try:
        draft = tools.take_draft(req.draft_token)
    except tools.ToolError:
        return await _confirmed_order(request_id, headers, req.exchange_rate, missing_status=503)
    if not draft:
        return await _confirmed_order(request_id, headers, req.exchange_rate)
    if draft.get("expires_in") and time.time() - draft["created_at"] > draft["expires_in"]:
        return await _confirmed_order(request_id, headers, req.exchange_rate, missing_status=410)

    owner = draft.get("userId")
    if owner != user_id and not auth.is_admin(payload):
        raise HTTPException(status_code=403, detail="草稿不属于当前用户，无法确认")

    try:
        rate = tools.normalize_rate(draft.get("currency"),
                                    draft.get("exchangeRate") if req.exchange_rate is None
                                    else req.exchange_rate)
    except tools.ToolError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    payload_erp = {
        "supplierId": draft["supplierId"],
        "orderDate": draft["orderDate"],
        "expectDate": draft.get("expectDate"),
        "currency": draft["currency"],
        "exchangeRate": rate,
        "remark": "由智能助理生成（已人工确认）",
        "items": [
            {"itemId": i["itemId"], "qty": i["qty"], "price": i["price"], "expectDate": i.get("expectDate")}
            for i in draft["items"]
        ],
    }
    order_id = await _confirmation_erp("POST", "/erp/po",
                                        {**headers, "Idempotency-Key": request_id}, payload_erp)
    try:
        tools.drop_draft(req.draft_token)
    except tools.ToolError:
        logger.warning("订单已创建，草稿清理失败，草稿会自动过期")
    return _confirmation_result(order_id, rate)


async def _confirmation_erp(method: str, path: str, headers: dict, data: dict | None = None):
    try:
        async with httpx.AsyncClient(base_url=config.ERP_BASE_URL, timeout=20, trust_env=False) as client:
            response = await client.request(method, path, json=data, headers=headers)
        body = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(status_code=503, detail="暂时无法取得确认结果，请重试同一草稿") from exc
    if body.get("code") != 200:
        code = body.get("code")
        raise HTTPException(status_code=code if code in (401, 403, 409) else 400,
                            detail=body.get("msg") or "落库失败")
    return body.get("data")


async def _confirmed_order(request_id: str, headers: dict, requested_rate: Decimal | None,
                           missing_status: int = 404) -> dict:
    result = await _confirmation_erp("GET", f"/erp/po/confirmations/{request_id}", headers)
    if not result:
        message = "草稿存储不可用，请稍后重试" if missing_status == 503 else "草稿不存在或已过期"
        raise HTTPException(status_code=missing_status, detail=message)
    rate = Decimal(str(result["exchangeRate"]))
    if requested_rate is not None:
        # 数据库使用 DECIMAL(18,6)。比较时采用与存储相同的精度。
        if abs(requested_rate) >= Decimal("1e12") or requested_rate.quantize(
            Decimal("0.000001"), rounding=ROUND_HALF_UP
        ) != rate:
            raise HTTPException(status_code=409, detail="订单已确认，不能通过重试更改汇率")
    return _confirmation_result(result["orderId"], float(rate))


def _confirmation_result(order_id, rate: float) -> dict:
    return {"orderId": order_id, "message": "采购订单已创建（草稿状态）", "exchangeRate": rate}


@app.get("/audit/{session_id}")
async def list_audit(session_id: str, request: Request) -> dict:
    token = request.query_params.get("token") or ""
    if not token:
        auth_header = request.headers.get("Authorization") or ""
        token = auth_header[7:] if auth_header.lower().startswith("bearer ") else ""
    payload = await require_user(token)

    params: list = [session_id]
    sql = ("select id, session_id, user_id, question, intent, tool_name, latency_ms, "
           "       token_in, token_out, is_denied, create_time "
           "  from ai_audit_log where session_id = %s")
    if not auth.is_admin(payload):
        uid = auth.user_id(payload)
        sql += " and user_id = %s"
        params.append(uid)
    sql += " order by create_time desc limit 50"
    return {"rows": db.query(sql, tuple(params))}


@app.post("/debug/tool/{name}")
async def debug_tool(name: str, req: ToolCallRequest) -> dict:
    """调试用：直接调用单个工具（绕过模型）。默认关闭；开启后仍强制验签。"""
    if not config.ENABLE_DEBUG_TOOLS:
        raise HTTPException(status_code=404, detail="调试端点已关闭（ENABLE_DEBUG_TOOLS=0）")
    payload = await require_user(req.token)
    ctx = ToolContext(token=req.token, user_id=auth.user_id(payload), session_id="debug")
    try:
        return {"ok": True, "result": await tools.dispatch(name, req.args, ctx)}
    except tools.ToolError as exc:
        return {"ok": False, "error": str(exc)}
