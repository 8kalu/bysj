"""Agent Loop：规划 → 调工具 → 组装产物块。

产物块（blocks）是给前端右栏渲染的结构化数据，不是纯文本。
"""
from __future__ import annotations

import json
import time

from . import config, llm, tools
from .tools import ToolContext

SYSTEM_PROMPT = """你是企业 ERP 系统里的采购业务助理，服务对象是采购员和业务员。

你可以使用这些工具：
- search_docs / get_doc_snippet：查公司制度、合同、手册
- query_purchase_orders / query_order_detail：查采购订单
- query_stock：查库存
- get_supplier_profile：查供应商档案
- get_kpi：查业务指标
- create_po_draft：生成采购草稿（不会直接落库）

工作规则：
1. 涉及"制度怎么规定""合同怎么约定"必须先检索文档，不要凭常识回答。
2. 涉及具体单据、金额、库存必须先查库，不要编造单号或数字。
3. 查不到就直说查不到，并说明缺什么条件；禁止猜测。
4. 引用文档时保留条款号，方便用户核对原文。
5. 只有用户明确要求下单时才调用 create_po_draft，并提醒需要人工确认。
6. 回答用中文，简洁，先给结论再给依据。不要输出 SQL。

输出要求：先用一两句话给结论，再分点给依据。不要重复工具返回的原始 JSON。"""


async def run(session_id: str, question: str, ctx: ToolContext,
              history: list[dict] | None = None, emit=None) -> dict:
    """执行一次对话。

    :param emit: 可选的异步回调，用于流式推送进度：
                 {"type": "step_start" | "step_end" | "block", ...}
    """
    started = time.time()
    messages: list[dict] = [{"role": "system", "content": SYSTEM_PROMPT}]
    for item in history or []:
        if item.get("role") in ("user", "assistant") and item.get("content"):
            messages.append({"role": item["role"], "content": item["content"]})
    messages.append({"role": "user", "content": question})

    trace_tools: list[dict] = []
    blocks: list[dict] = []
    prompt_tokens = completion_tokens = 0
    is_mock = False
    reply = ""

    for _ in range(config.MAX_STEPS):
        result = await llm.chat(messages, tools.schemas())
        is_mock = is_mock or bool(result.get("mock"))
        usage = result.get("usage") or {}
        prompt_tokens += int(usage.get("prompt_tokens") or 0)
        completion_tokens += int(usage.get("completion_tokens") or 0)

        calls = result.get("tool_calls") or []
        if not calls:
            reply = (result.get("content") or "").strip()
            break

        messages.append({
            "role": "assistant",
            "content": result.get("content"),
            "tool_calls": [
                {
                    "id": call["id"],
                    "type": "function",
                    "function": {"name": call["name"], "arguments": json.dumps(call["arguments"], ensure_ascii=False)},
                }
                for call in calls
            ],
        })

        for call in calls:
            name, args = call["name"], call["arguments"]
            began = time.time()
            await _emit(emit, {"type": "step_start", "tool": name, "args": args})
            try:
                payload = await tools.dispatch(name, args, ctx)
                status = "ok"
            except tools.ToolError as exc:
                payload = {"error": str(exc)}
                status = "error"
            except Exception as exc:  # noqa: BLE001
                payload = {"error": f"工具异常：{exc}"}
                status = "error"

            elapsed = int((time.time() - began) * 1000)
            trace_tools.append({
                "name": name, "args": args, "status": status,
                "ms": elapsed,
            })
            await _emit(emit, {"type": "step_end", "tool": name, "status": status, "ms": elapsed})

            new_blocks = _to_blocks(name, payload)
            blocks.extend(new_blocks)
            for block in new_blocks:
                await _emit(emit, {"type": "block", "block": block})

            messages.append({
                "role": "tool",
                "tool_call_id": call["id"],
                "content": json.dumps(payload, ensure_ascii=False, default=str)[:6000],
            })
    else:
        reply = "这个问题的处理步骤过多，我先停下。可以再给一些限定条件，比如时间范围或具体供应商。"

    return {
        "sessionId": session_id,
        "reply": reply,
        "blocks": blocks,
        "trace": {
            "tools": trace_tools,
            "latencyMs": int((time.time() - started) * 1000),
            "promptTokens": prompt_tokens,
            "completionTokens": completion_tokens,
            "mock": is_mock,
        },
    }


# ---------------------------------------------------------------- 产物块

async def _emit(emit, payload: dict) -> None:
    """安全地推送一个事件；没有订阅者时静默跳过。"""
    if emit is None:
        return
    try:
        await emit(payload)
    except Exception:  # noqa: BLE001
        # 订阅端断开不应该影响业务流程
        pass


def _to_blocks(tool_name: str, payload: dict) -> list[dict]:
    if payload.get("error"):
        return [{"type": "text", "title": "工具执行失败", "text": payload["error"]}]

    if tool_name == "search_docs":
        hits = payload.get("hits") or []
        if not hits:
            return [{"type": "text", "title": "检索结果", "text": "知识库中没有匹配的条款。"}]
        return [{
            "type": "citation_list",
            "title": f"引用条款（{len(hits)} 条）",
            "items": [
                {
                    "chunkId": h["chunk_id"],
                    "docId": h["doc_id"],
                    "docTitle": h["doc_title"],
                    "clauseNo": h["clause_no"],
                    "clausePath": h["clause_path"],
                    "title": h["title"],
                    "snippet": h["snippet"],
                    "page": h.get("page_no"),
                    "anchor": h.get("anchor"),
                    "score": round(h.get("score", 0), 4),
                }
                for h in hits
            ],
        }]

    if tool_name == "get_doc_snippet":
        return [{
            "type": "citation",
            "title": "条款原文",
            "docTitle": payload.get("doc_title"),
            "clauseNo": payload.get("clause_no"),
            "text": payload.get("content"),
            "page": payload.get("page_no"),
            "anchor": payload.get("anchor"),
        }]

    if tool_name in ("query_purchase_orders", "query_order_detail"):
        rows = payload.get("rows") if tool_name == "query_purchase_orders" else payload.get("items")
        if tool_name == "query_order_detail":
            order = payload.get("order") or {}
            blocks = [{
                "type": "kpi",
                "title": f"订单 {order.get('orderNo')}",
                "items": [
                    {"label": "状态", "value": order.get("status")},
                    {"label": "金额", "value": f"{order.get('currency')} {order.get('totalAmount')}"},
                    {"label": "期望到货", "value": str(order.get("expectDate") or "")[:10]},
                ],
            }]
        else:
            blocks = []
        rows = rows or []
        if rows:
            is_order = tool_name == "query_purchase_orders"
            columns = (["orderNo", "supplierId", "status", "totalQty", "totalAmount", "expectDate"]
                       if is_order else
                       ["lineNo", "itemId", "qty", "receivedQty", "price", "amount"])
            blocks.append({
                "type": "table",
                "title": "订单列表" if is_order else "订单明细",
                "columns": columns,
                "rows": [{c: _cell(r.get(c)) for c in columns} for r in rows],
            })
        return blocks

    if tool_name == "query_stock":
        rows = payload.get("rows") or []
        if not rows:
            return [{"type": "text", "title": "库存", "text": "没有查到库存记录。"}]
        return [{
            "type": "table",
            "title": "库存",
            "columns": ["itemId", "warehouseId", "batchNo", "qty", "lockedQty"],
            "rows": [{c: _cell(r.get(c)) for c in ["itemId", "warehouseId", "batchNo", "qty", "lockedQty"]}
                     for r in rows],
        }]

    if tool_name == "get_supplier_profile":
        sup = payload.get("supplier") or {}
        return [{
            "type": "kpi",
            "title": f"供应商 {sup.get('supplierName')}",
            "items": [
                {"label": "等级", "value": sup.get("level")},
                {"label": "账期", "value": f"{sup.get('paymentDays')} 天"},
                {"label": "币种", "value": sup.get("currency")},
                {"label": "历史订单", "value": f"{payload.get('order_count', 0)} 张"},
            ],
        }]

    if tool_name == "get_kpi":
        return [{
            "type": "kpi",
            "title": f"指标 {payload.get('metric')}",
            "items": [
                {"label": "数值", "value": f"{payload.get('value')} {payload.get('unit') or ''}"},
                {"label": "样本", "value": payload.get("sample")},
            ],
        }]

    if tool_name == "create_po_draft":
        return [{
            "type": "draft",
            "title": "采购订单草稿（待确认）",
            "confirmToken": payload.get("token"),
            "expiresIn": payload.get("expires_in"),
            "summary": {
                "supplierName": payload.get("supplierName"),
                "currency": payload.get("currency"),
                "orderDate": payload.get("orderDate"),
                "totalAmount": payload.get("totalAmount"),
            },
            "items": payload.get("items") or [],
        }]

    return []


def _cell(value):
    if value is None:
        return ""
    if isinstance(value, (int, float)):
        return value
    text = str(value)
    return text[:10] if len(text) >= 19 and text[4] == "-" else text
