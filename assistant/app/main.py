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
import json
import logging
import time
import uuid
from decimal import Decimal, ROUND_HALF_UP

import httpx
from fastapi import FastAPI, HTTPException, Path, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from . import agent, audit, auth, config, db, draft_store, rag, tools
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

    question: str = Field(max_length=4000)
    token: str
    session_id: str = Field("", alias="sessionId", pattern=r"^[A-Za-z0-9_-]{0,64}$")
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
    if not auth.user_id(payload):
        raise HTTPException(status_code=401, detail="登录状态无效或已失效，请重新登录")
    return payload


def new_session_id() -> str:
    return uuid.uuid4().hex


# M3-01：进行中的 SSE 生成任务（单实例内有效，run 结束即从字典移除）
# 结构：{runId: {task, queue, userId, sessionId, question, started, cancelled}}
ACTIVE_RUNS: dict[str, dict] = {}
END_MARKER = {"type": "__end__"}
AUDIT_TASKS: set[asyncio.Task] = set()


def _sse(event: dict) -> str:
    """SSE 帧格式。事件体统一走 data 字段，前端只需解析 JSON。"""
    return "data: " + json.dumps(event, ensure_ascii=False, default=str) + "\n\n"


async def _save_turn(ctx: ToolContext, question: str, dept_id: int | None, outcome: dict) -> str:
    trace = outcome["trace"]
    return await asyncio.to_thread(
        audit.write,
        event_key=ctx.audit_event_key,
        session_id=ctx.session_id,
        user_id=ctx.user_id,
        dept_id=dept_id,
        question=question,
        intent=",".join(dict.fromkeys(t["name"] for t in trace["tools"])) or "chat",
        tool_trace=trace["tools"],
        blocks=outcome["blocks"],
        answer=outcome["reply"],
        latency_ms=trace["latencyMs"],
        token_in=trace["promptTokens"],
        token_out=trace["completionTokens"],
        memory=outcome.pop("_memory"),
    )


async def _save_cancel(ctx: ToolContext, question: str, dept_id: int | None, started: float) -> None:
    try:
        await asyncio.to_thread(
            audit.write, event_key=ctx.audit_event_key, session_id=ctx.session_id, user_id=ctx.user_id,
            dept_id=dept_id, question=question, intent="cancelled", tool_trace=[], blocks=[],
            answer="", latency_ms=int((time.monotonic() - started) * 1000), token_in=0, token_out=0,
        )
    except Exception:  # noqa: BLE001
        logger.error("取消会话的审计写入失败")


def _bearer(request: Request) -> str:
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    return token if scheme.lower() == "bearer" else ""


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
    question = req.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="请输入问题")
    payload = await require_user(req.token)
    ctx = ToolContext(req.token, auth.user_id(payload), req.session_id or new_session_id(), uuid.uuid4().hex)
    try:
        memory = await asyncio.to_thread(audit.memory, ctx.session_id, ctx.user_id)
        outcome = await agent.run(ctx.session_id, question, ctx, memory)
        outcome["auditId"] = await _save_turn(ctx, question, auth.dept_id(payload), outcome)
    except Exception as exc:  # noqa: BLE001
        logger.error("对话或审计失败：%s", type(exc).__name__)
        raise HTTPException(status_code=503, detail="助理暂未完成本轮处理，请重试") from exc
    return outcome


@app.post("/chat/stream")
async def chat_stream(req: ChatRequest) -> StreamingResponse:
    question = req.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="请输入问题")
    payload = await require_user(req.token)
    run_id = uuid.uuid4().hex
    ctx = ToolContext(req.token, auth.user_id(payload), req.session_id or new_session_id(), run_id)
    dept_id = auth.dept_id(payload)
    started = time.monotonic()
    step_delay = (min(req.step_delay_ms, 5000) / 1000.0
                  if config.ENABLE_DEBUG_TOOLS and req.step_delay_ms > 0 else 0.0)
    queue: asyncio.Queue = asyncio.Queue()

    async def runner() -> dict:
        try:
            memory = await asyncio.to_thread(audit.memory, ctx.session_id, ctx.user_id)
            return await agent.run(ctx.session_id, question, ctx, memory, emit=queue.put, step_delay=step_delay)
        finally:
            queue.put_nowait(END_MARKER)

    async def generator():
        task = asyncio.create_task(runner())
        entry = {"task": task, "queue": queue, "userId": ctx.user_id, "cancelled": False}
        ACTIVE_RUNS[run_id] = entry
        terminal = False
        try:
            yield _sse({"type": "meta", "runId": run_id, "sessionId": ctx.session_id})
            while (event := await queue.get()) is not END_MARKER:
                if event["type"] != "cancelled":
                    yield _sse(event)
            if entry["cancelled"]:
                await _save_cancel(ctx, question, dept_id, started)
                terminal = True
                yield _sse({"type": "cancelled", "runId": run_id, "message": "已停止生成"})
                return

            outcome = await task
            outcome["auditId"] = await _save_turn(ctx, question, dept_id, outcome)
            terminal = True
            yield _sse({"type": "done", "runId": run_id, **outcome})
        except Exception as exc:  # noqa: BLE001
            terminal = True
            logger.error("流式对话或审计失败：%s", type(exc).__name__)
            yield _sse({"type": "error", "message": "助理暂未完成本轮处理，请重试"})
        finally:
            ACTIVE_RUNS.pop(run_id, None)
            if not task.done():
                task.cancel()
            if not terminal:
                pending = asyncio.create_task(_save_cancel(ctx, question, dept_id, started))
                AUDIT_TASKS.add(pending)
                pending.add_done_callback(AUDIT_TASKS.discard)

    return StreamingResponse(
        generator(), media_type="text/event-stream",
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
    entry["queue"].put_nowait(END_MARKER)
    entry["task"].cancel()
    return {"ok": True, "runId": req.run_id, "status": "cancelling"}


async def _draft_for_user(req: ConfirmRequest, payload: dict, draft: dict) -> float:
    if draft.get("userId") != auth.user_id(payload) and not auth.is_admin(payload):
        raise HTTPException(status_code=403, detail="草稿不属于当前用户")
    if time.time() >= draft["created_at"] + draft["expires_in"]:
        raise HTTPException(status_code=410, detail="草稿已过期，请重新生成")
    if draft.get("auditEventKey"):
        try:
            committed = await asyncio.to_thread(audit.draft_is_audited, draft["auditEventKey"],
                                                draft["userId"], draft_store.request_id(req.draft_token))
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=503, detail="暂时无法核对草稿审计记录，请重试") from exc
        if not committed:
            raise HTTPException(status_code=409, detail="草稿所在的会话尚未完成，请重新生成")
    try:
        return tools.normalize_rate(draft["currency"],
                                    draft["exchangeRate"] if req.exchange_rate is None else req.exchange_rate)
    except tools.ToolError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/draft/preview")
async def preview_draft(req: ConfirmRequest) -> dict:
    payload = await require_user(req.token)
    try:
        draft = await asyncio.to_thread(tools.take_draft, req.draft_token)
    except tools.ToolError as exc:
        raise HTTPException(status_code=503, detail="草稿暂不可读取，请重试") from exc
    if not draft:
        raise HTTPException(status_code=404, detail="草稿不存在或已过期")
    rate = await _draft_for_user(req, payload, draft)
    total, amount_base = tools.draft_amounts(draft["items"], rate)
    return {"supplierId": draft["supplierId"], "supplierName": draft["supplierName"],
            "currency": draft["currency"], "exchangeRate": str(rate), "totalAmount": str(total),
            "amountBase": str(amount_base), "orderDate": draft["orderDate"], "expectDate": draft.get("expectDate"),
            "items": draft["items"], "expiresAt": int((draft["created_at"] + draft["expires_in"]) * 1000)}


@app.post("/draft/confirm")
async def confirm(req: ConfirmRequest) -> dict:
    payload = await require_user(req.token)
    request_id = draft_store.request_id(req.draft_token)
    headers = {"Authorization": f"Bearer {req.token}", "clientid": config.ERP_CLIENT_ID}

    try:
        draft = await asyncio.to_thread(tools.take_draft, req.draft_token)
    except tools.ToolError:
        return await _confirmed_order(request_id, headers, req.exchange_rate, missing_status=503)
    if not draft:
        return await _confirmed_order(request_id, headers, req.exchange_rate)
    if time.time() >= draft["created_at"] + draft["expires_in"]:
        return await _confirmed_order(request_id, headers, req.exchange_rate, missing_status=410)
    rate = await _draft_for_user(req, payload, draft)

    payload_erp = {
        "supplierId": draft["supplierId"],
        "orderDate": draft["orderDate"],
        "expectDate": draft.get("expectDate"),
        "currency": draft["currency"],
        "exchangeRate": str(rate),
        "remark": "由智能助理生成（已人工确认）",
        "items": [
            {"itemId": i["itemId"], "qty": i["qty"], "price": i["price"], "expectDate": i.get("expectDate")}
            for i in draft["items"]
        ],
    }
    create_headers = {**headers, "Idempotency-Key": request_id}
    if draft.get("sessionId"):
        create_headers["X-ERP-Assistant-Session"] = draft["sessionId"]
    await _confirmation_erp("POST", "/erp/po", create_headers, payload_erp)
    result = await _confirmed_order(request_id, headers, None)
    try:
        await asyncio.to_thread(tools.drop_draft, req.draft_token)
    except tools.ToolError:
        logger.warning("订单已创建，草稿清理失败，草稿会自动过期")
    return result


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
    return {**result, "exchangeRate": float(rate), "message": "采购订单已创建（草稿状态）"}


@app.get("/sessions/{session_id}")
async def get_session(request: Request, session_id: str = Path(pattern=r"^[A-Za-z0-9_-]{1,64}$")) -> dict:
    payload = await require_user(_bearer(request))
    return {"messages": await asyncio.to_thread(audit.history, session_id, auth.user_id(payload))}


@app.get("/audit/{session_id}")
async def list_audit(request: Request, session_id: str = Path(pattern=r"^[A-Za-z0-9_-]{1,64}$")) -> dict:
    payload = await require_user(_bearer(request))
    user_id = None if auth.is_admin(payload) else auth.user_id(payload)
    return {"rows": await asyncio.to_thread(audit.entries, session_id, user_id)}


@app.get("/citations/{chunk_id}")
async def read_citation(chunk_id: int, request: Request) -> dict:
    await require_user(_bearer(request))
    row = await asyncio.to_thread(rag.retriever.get_chunk, chunk_id)
    if not row:
        raise HTTPException(status_code=404, detail="条款已停用、过期或不存在")
    return row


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
