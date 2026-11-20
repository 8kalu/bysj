"""Agent Loop：规划 → 调工具 → 组装产物块。

产物块（blocks）是给前端右栏渲染的结构化数据，不是纯文本。
"""
from __future__ import annotations

import asyncio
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
   用户给的编号（如「供应商 3000001」「物料 1000001」）是**主键 ID**，用对应工具的主键参数传，
   不要当名称或编码去猜（实测按名称/编码查会空手而归）。
3. 查不到就直说查不到，并说明缺什么条件；禁止猜测。
4. 引用文档时保留条款号，方便用户核对原文。
5. 只有用户明确要求下单时才调用 create_po_draft，并提醒需要人工确认。
6. 供应商是外币币种时，生成草稿前必须先问用户「原币兑 CNY 汇率是多少」，拿到后把 exchange_rate 传给 create_po_draft；草稿里的 lastRate 只是参考值，不能自动采用。
7. 回答用中文，简洁，先给结论再给依据。不要输出 SQL。
8. search_docs 返回 confidence=weak 或带 note 时，说明知识库没有直接依据：只能回答「公司制度/合同里没有相关规定」，
   不得把撞词条款当依据作答；只有 confidence=strong 才可引用，并保留条款号。
9. 工具返回 truncated=true 时，说明样本被截断：**不得**用「这 N 条里没有」推断「不存在」，
   要么提高 page_size 重查，要么改用该工具的专用参数（如 overdue_only）或 get_kpi 的口径；
   回答里必须说明「只核对了前 N 条」。
10. 问「超期未入库 / 过了到货日还没到」时用 query_purchase_orders(overdue_only=true)，不要自己筛列表。
11. 报库存必须区分口径：`qtyTotal` 是账面、`lockedTotal` 是已锁定、`availableTotal` 才是可用。
    用户只问「还有多少库存」时，把账面和可用都说出来（如「账面 X，其中锁定 Y，可用 Z」），
    不要只说一个数字，更不要自己把 rows 再加一遍（工具已算好合计）。
12. query_order_detail 返回 `matchedBy=fuzzy` 时，说明单号没精确命中：先让用户确认候选单号，
    不能把候选里第一张的明细当成用户要的那张。

输出要求：先用一两句话给结论，再分点给依据。不要重复工具返回的原始 JSON。"""


async def run(session_id: str, question: str, ctx: ToolContext,
              history: list[dict] | None = None, emit=None,
              step_delay: float = 0.0) -> dict:
    """执行一次对话。

    :param emit: 可选的异步回调，用于流式推送进度：
                 {"type": "step_start" | "step_end" | "block", ...}
    :param step_delay: 每个工具步骤前的人为延迟（秒）。仅 M3-01 验收用，
                       由 /chat/stream 在 ENABLE_DEBUG_TOOLS=1 时才传入，生产恒为 0。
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
            # 验收专用：制造「执行到一半」的可取消窗口；生产 step_delay 恒为 0
            if step_delay > 0:
                await asyncio.sleep(step_delay)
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
        confidence = payload.get("confidence") or ("strong" if hits else "none")
        if not hits:
            return [{"type": "text", "title": "检索结果", "text": "知识库中没有匹配的条款。"}]
        blocks: list[dict] = []
        if confidence != "strong":
            blocks.append({
                "type": "text",
                "title": "低置信度检索",
                "text": "只命中了零散字面词，以下条款未必与问题相关；请勿据此下结论。",
            })
        blocks.append({
            "type": "citation_list",
            "title": f"引用条款（{len(hits)} 条）",
            "confidence": confidence,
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
                    "matchedTerms": h.get("matched_terms", 0),
                }
                for h in hits
            ],
        })
        return blocks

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
                    {"label": "状态", "value": order.get("statusLabel") or order.get("status")},
                    {"label": "金额", "value": f"{order.get('currency')} {order.get('totalAmount')}"},
                    {"label": "期望到货", "value": str(order.get("expectDate") or "")[:10]},
                ],
            }]
            # 单号是模糊匹配时必须让用户看见，否则会把别的单的明细当成自己的
            if payload.get("matchedBy") == "fuzzy":
                cands = payload.get("candidates") or []
                blocks.append({
                    "type": "text",
                    "title": "单号只能模糊匹配",
                    "text": ("没有单号完全相同的订单，上面是模糊命中的第一张。候选："
                             + "、".join(str(c.get("orderNo")) for c in cands[:5])
                             + "。请核对完整单号。"),
                })
        else:
            blocks = []
        rows = rows or []
        if rows:
            is_order = tool_name == "query_purchase_orders"
            columns = (["orderNo", "supplierId", "statusLabel", "totalQty", "totalAmount", "expectDate"]
                       if is_order else
                       ["lineNo", "itemId", "qty", "receivedQty", "price", "amount"])
            blocks.append({
                "type": "table",
                "title": "订单列表" if is_order else "订单明细",
                "columns": columns,
                "rows": [{c: _cell(r.get(c)) for c in columns} for r in rows],
            })
        # 样本被截断时必须让用户看见，否则「只看到 20 条」会被当成「就这些」
        if payload.get("truncated"):
            blocks.append({
                "type": "text",
                "title": "仅显示部分结果",
                "text": (f"共 {payload.get('total')} 条，这里只列前 {payload.get('returned')} 条。"
                         "「没看到」不等于「不存在」，需要完整清单请说明筛选条件。"),
            })
        return blocks

    if tool_name == "query_stock":
        rows = payload.get("rows") or []
        if not rows:
            return [{"type": "text", "title": "库存",
                     "text": "该物料在库存表里没有记录（不是 0，是没入过库）。"}]
        blocks = [{
            "type": "kpi",
            "title": f"库存（物料 {payload.get('item_id')}）",
            "items": [
                {"label": "账面", "value": payload.get("qtyTotal")},
                {"label": "已锁定", "value": payload.get("lockedTotal")},
                {"label": "可用", "value": payload.get("availableTotal")},
            ],
        }]
        by_wh = payload.get("byWarehouse") or []
        if by_wh:
            blocks.append({
                "type": "table",
                "title": "分仓明细",
                "columns": ["warehouseId", "qty", "lockedQty", "available"],
                "rows": [{c: _cell(r.get(c)) for c in ["warehouseId", "qty", "lockedQty", "available"]}
                         for r in by_wh],
            })
        # 截断必须显式提示：合计是按拿到的行算的
        if payload.get("truncated"):
            blocks.append({
                "type": "text",
                "title": "合计可能偏低",
                "text": (f"接口共 {payload.get('total')} 行，只取到 {payload.get('returned')} 行。"),
            })
        return blocks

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
        blocks = [{
            "type": "kpi",
            "title": f"指标 {payload.get('metric')}",
            "items": [
                {"label": "数值", "value": f"{payload.get('value')} {payload.get('unit') or ''}"},
                {"label": "样本", "value": payload.get("sample")},
            ],
        }]
        nos = payload.get("orderNos") or []
        if nos:
            blocks.append({
                "type": "text",
                "title": f"涉及订单（{len(nos)} 张）",
                "text": "、".join(str(n) for n in nos),
            })
        if payload.get("truncated"):
            blocks.append({
                "type": "text",
                "title": "指标基于部分样本",
                "text": f"只取到 {payload.get('sample')} 条明细，数值可能偏低。",
            })
        return blocks

    if tool_name == "create_po_draft":
        return [{
            "type": "draft",
            "title": "采购订单草稿（待确认）",
            "confirmToken": payload.get("token"),
            "expiresIn": payload.get("expires_in"),
            "summary": {
                "supplierName": payload.get("supplierName"),
                "currency": payload.get("currency"),
                "exchangeRate": payload.get("exchangeRate"),
                "amountBase": payload.get("amountBase"),
                "lastRate": payload.get("lastRate"),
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
