"""按问题类型取证，使用本轮核对的 ERP 数据和条款原文生成回答。"""
from __future__ import annotations

import asyncio
import re
import time
from unicodedata import normalize

from . import config, grounding, llm, routing, tools
from .tools import ToolContext

PLANNER_PROMPT = """为 ERP 采购工作台选择一个只读工具。只提取本轮问题中明确给出的查询对象。
保留物料编码、供应商编码或名称中的字符，数字主键使用 ID 参数。缺少对象或工具不支持用户指定的范围时不调用工具。
工作台会直接呈现工具结果，无需回答用户，也无需给出任何推断。"""
NO_EVIDENCE = "当前知识库未找到直接依据。可以用《》标明制度或合同名称，也可以补充具体条款。"
CLARIFICATIONS = {
    "get_supplier_profile": "请提供要核对的供应商完整名称、编码或 ID。",
    "query_stock": "请提供物料编码或 ID。可同时指定仓库 ID。",
}


def _planned_read(call: dict, question: str) -> routing.Call | None:
    """模型可以提取只读参数，查询对象必须明确出现在本轮问题中。"""
    name, args = call.get("name"), call.get("arguments")
    if name not in CLARIFICATIONS or not isinstance(args, dict):
        return None
    keys = (("item_id", "item_code") if name == "query_stock" else ("supplier_id", "keyword"))
    if set(args) - set(keys) or len(args) != 1:
        return None
    key, value = next(iter(args.items()))
    if type(value) not in (int, str):
        return None
    anchor = normalize("NFKC", str(value)).strip()
    text = normalize("NFKC", question)
    if not anchor or not re.search(r"(?<![A-Za-z0-9_-])" + re.escape(anchor) + r"(?![A-Za-z0-9_-])", text, re.I):
        return None
    if key.endswith("_id"):
        if not anchor.isascii() or not anchor.isdecimal() or int(anchor) == 0:
            return None
        entity = "物料" if name == "query_stock" else "供应商"
        if not re.search(rf"{entity}(?:主键|编号|ID)?\s*[:：]?\s*{anchor}(?!\d)", text, re.I):
            return None
        return name, {key: int(anchor)}
    return name, {key: anchor}


async def run(session_id: str, question: str, ctx: ToolContext,
              memory: dict | None = None, emit=None, step_delay: float = 0.0) -> dict:
    started = time.monotonic()
    previous = memory or {}
    plan = routing.route(question, previous, tools.business_today())
    calls = plan.calls
    configured = config.llm_enabled()
    trace_tools: list[dict] = []
    blocks: list[dict] = []
    replies = [plan.message] if plan.message else []
    usage: dict = {}
    model_used = False
    verified: dict = {"pendingDraft": None}
    if plan.order_refs is not None or plan.kind in {"draft", "draft_details"}:
        verified["orderNumbers"] = []
    if plan.item_scope:
        verified["item"] = None
    if plan.supplier_scope:
        verified["supplier"] = None

    if plan.planner_tools:
        if configured:
            model_used = True
            schemas = [schema for schema in tools.schemas() if schema["function"]["name"] in plan.planner_tools]
            try:
                result = await llm.chat([
                    {"role": "system", "content": PLANNER_PROMPT},
                    {"role": "user", "content": question},
                ], schemas)
            except Exception:  # noqa: BLE001
                result = {}
            usage = result.get("usage") or {}
            proposed = result.get("tool_calls") or []
            if len(proposed) == 1 and isinstance(proposed[0], dict) and proposed[0].get("name") in plan.planner_tools:
                approved = _planned_read(proposed[0], question)
                if approved:
                    calls = (approved,)
        if not calls:
            replies.append(CLARIFICATIONS[next(iter(plan.planner_tools))])

    async def invoke(name: str, args: dict) -> tuple[dict, str]:
        began = time.monotonic()
        await _emit(emit, {"type": "step_start", "tool": name, "args": args})
        if step_delay > 0:
            await asyncio.sleep(step_delay)
        try:
            payload, status = await tools.dispatch(name, args, ctx), "ok"
        except tools.ExchangeRateRequired as exc:
            payload, status = {"error": str(exc)}, "needs_input"
            verified["pendingDraft"] = {key: value for key, value in args.items() if key != "exchange_rate"}
        except tools.ToolError as exc:
            payload, status = {"error": str(exc)}, "error"
        except Exception:  # noqa: BLE001
            payload, status = {"error": "工具暂不可用，请稍后重试。"}, "error"

        elapsed = int((time.monotonic() - began) * 1000)
        trace_tools.append({"name": name, "args": args, "status": status, "ms": elapsed})
        await _emit(emit, {"type": "step_end", "tool": name, "status": status, "ms": elapsed})
        return payload, status

    async def add_blocks(items: list[dict]) -> None:
        for block in items:
            blocks.append(block)
            # 确认令牌随写入审计后的 done 一起交付。
            if block["type"] != "draft":
                await _emit(emit, {"type": "block", "block": block})

    found_orders = []
    cited: dict[int, dict] = {}
    candidates: dict[int, dict] = {}
    minimum_steps = len(calls) + sum(name == "search_docs" for name, _ in calls)
    if minimum_steps > config.MAX_STEPS:
        replies.append("单次可核对的单据和资料数量有限，请缩小查询范围。")
        calls = ()
    for index, (name, args) in enumerate(calls):
        payload, status = await invoke(name, args)
        if status != "ok":
            replies.append(payload["error"])
            if name == "create_po_draft" and previous.get("pendingDraft") and routing.is_rate_reply(question):
                verified["pendingDraft"] = previous["pendingDraft"]
            continue

        if name == "search_docs":
            hits = payload["hits"]
            scope = {key: args[key] for key in ("doc_type", "doc_title") if key in args}
            remaining_steps = sum(2 if step == "search_docs" else 1 for step, _ in calls[index + 1:])
            limit = max(0, config.MAX_STEPS - len(trace_tools) - remaining_steps)
            for hit in grounding.select_excerpt(args["query"], hits)[:limit]:
                original, read_status = await invoke("get_doc_snippet", {"chunk_id": hit["chunk_id"]})
                if read_status != "ok":
                    continue
                excerpt = grounding.excerpt_reply(args["query"], hit, original, scope)
                if excerpt:
                    fields = ("doc_title", "clause_no", "clause_path", "page_no", "anchor", "title")
                    refreshed = {**hit, **{key: original[key] for key in fields}}
                    refreshed["snippet"] = original["content"][:120]
                    key = hit["chunk_id"]
                    if key not in cited:
                        cited[key] = _citation_item(refreshed)
                        replies.append(f"{excerpt} [{len(cited)}]")
                    break
            else:
                label = scope.get("doc_title") or scope.get("doc_type")
                replies.append(f"{label}范围内未找到直接依据。" if label and len(calls) > 1 else NO_EVIDENCE)
            candidates.update({hit["chunk_id"]: _citation_item(hit) for hit in hits})
            continue

        replies.append(grounding.business_reply(name, payload))
        await add_blocks(_to_blocks(name, payload))
        if name == "query_order_detail" and payload["matchedBy"] == "exact":
            found_orders.append(payload["order"]["orderNo"].upper())
        if name == "query_stock" and (payload.get("itemCode") or payload["returned"]):
            verified["item"] = {"id": payload["item_id"], "warehouseId": payload.get("warehouse_id")}
        if name == "get_supplier_profile":
            supplier = payload["supplier"]
            verified["supplier"] = {"id": supplier["id"]}
            if plan.kind == "draft_details" and tools.is_foreign(supplier.get("currency")):
                replies.append("生成采购草稿还需给出原币兑人民币汇率，核对后再人工确认。")

    if plan.order_refs is not None and tuple(found_orders) == plan.order_refs:
        verified["orderNumbers"] = found_orders

    if cited:
        await add_blocks([{"type": "citation_list", "title": "已引用条款", "confidence": "strong", "items": list(cited.values())}])
    uncited = [item for key, item in candidates.items() if key not in cited]
    if uncited:
        await add_blocks([{"type": "candidate_list", "title": "候选条款", "confidence": "weak", "items": uncited}])

    return {
        "sessionId": session_id,
        "reply": "\n\n".join(replies),
        "blocks": blocks,
        "trace": {
            "route": plan.kind,
            "tools": trace_tools,
            "latencyMs": int((time.monotonic() - started) * 1000),
            "promptTokens": usage.get("prompt_tokens") or 0,
            "completionTokens": usage.get("completion_tokens") or 0,
            "mock": not configured,
            "modelUsed": model_used,
        },
        "_memory": verified,
    }


async def _emit(emit, payload: dict) -> None:
    """安全地推送一个事件；没有订阅者时静默跳过。"""
    if emit is None:
        return
    try:
        await emit(payload)
    except Exception:  # noqa: BLE001
        # 订阅端断开不应该影响业务流程
        pass


def _citation_item(hit: dict) -> dict:
    return {
        "chunkId": hit["chunk_id"],
        "docId": hit["doc_id"],
        "docTitle": hit["doc_title"],
        "clauseNo": hit["clause_no"],
        "clausePath": hit["clause_path"],
        "title": hit["title"],
        "snippet": hit["snippet"],
        "page": hit["page_no"],
        "anchor": hit["anchor"],
        "score": round(hit["score"], 4),
        "matchedTerms": hit["matched_terms"],
    }


def _to_blocks(tool_name: str, payload: dict) -> list[dict]:
    if tool_name in ("query_purchase_orders", "query_order_detail"):
        rows = payload.get("rows") if tool_name == "query_purchase_orders" else payload.get("items")
        if tool_name == "query_order_detail":
            order = payload.get("order") or {}
            if payload.get("matchedBy") == "fuzzy":
                candidates = payload.get("candidates") or []
                return [{
                    "type": "text",
                    "title": "请选择采购单",
                    "text": "候选单号：" + "、".join(str(c.get("orderNo")) for c in candidates[:5]),
                }]
            blocks = [{
                "type": "kpi",
                "title": f"订单 {order.get('orderNo')}",
                "items": [
                    {"label": "状态", "value": order.get("statusLabel") or order.get("status")},
                    {"label": "原币金额", "value": grounding.original_amount(order)},
                    {"label": "订单汇率", "value": grounding.quantity_text(order.get("exchangeRate"))},
                    {"label": "本位币金额（CNY）", "value": grounding.amount_text(order.get("amountBase"))},
                    {"label": "期望到货", "value": str(order.get("expectDate") or "")[:10] or "未填写"},
                ],
            }]
        else:
            blocks = []
        rows = rows or []
        if rows:
            is_order = tool_name == "query_purchase_orders"
            columns = (["orderNo", "supplierId", "statusLabel", "totalQty", "currency", "totalAmount", "expectDate"]
                       if is_order else
                       ["lineNo", "itemId", "qty", "receivedQty", "price", "amount"])
            blocks.append({
                "type": "table",
                "title": "订单列表" if is_order else "订单明细",
                "columns": columns,
                "rows": [{c: _cell(r.get(c)) for c in columns} for r in rows],
            })
        # 样本被截断时必须让用户看见，否则「只看到 20 条」会被当成「就这些」
        if payload.get("truncated") and not payload.get("scanIncomplete"):
            blocks.append({
                "type": "text",
                "title": "仅显示部分结果",
                "text": f"共 {payload['total']} 条，这里展示 {payload['returned']} 条。可补充筛选条件继续查询。",
            })
        return blocks

    if tool_name == "query_stock":
        rows = payload.get("rows") or []
        if not rows:
            return [{"type": "text", "title": "库存",
                     "text": "当前查询范围内未找到库存记录。"}]
        qty, locked, available = grounding.stock_quantities(payload)
        blocks = [{
            "type": "kpi",
            "title": f"库存（物料 {payload.get('item_id')}）",
            "items": [
                {"label": "账面", "value": qty},
                {"label": "已锁定", "value": locked},
                {"label": "可用", "value": available},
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
        days = sup.get("paymentDays")
        count = payload.get("order_count")
        return [{
            "type": "kpi",
            "title": f"供应商 {sup.get('supplierName')}",
            "items": [
                {"label": "等级", "value": sup.get("level")},
                {"label": "账期", "value": f"{days} 天" if days is not None else "未登记"},
                {"label": "币种", "value": sup.get("currency")},
                {"label": "可见采购订单", "value": f"{count} 张" if count is not None else "未取得"},
            ],
        }]

    if tool_name == "get_kpi":
        amount = payload["metric"] == "purchase_amount"
        unit = "元人民币" if amount else "张"
        value = grounding.amount_text(payload.get("valueExact", payload["value"])) if amount else payload["value"]
        blocks = [{
            "type": "kpi",
            "title": "已审核待入库采购金额" if amount else "已审核待入库超期采购单数",
            "items": [
                {"label": "数值", "value": f"{value} {unit}"},
                {"label": "核对订单数", "value": payload["sample"]},
                {"label": "下单期间" if amount else "截至", "value": (payload["period"] or "全部期间") if amount else payload["asOf"]},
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
            "expiresAt": int((payload["created_at"] + payload["expires_in"]) * 1000),
            "summary": {
                "supplierId": payload["supplierId"],
                "supplierName": payload.get("supplierName"),
                "currency": payload.get("currency"),
                "exchangeRate": payload.get("exchangeRate"),
                "amountBase": payload.get("amountBase"),
                "lastRate": payload.get("lastRate"),
                "orderDate": payload.get("orderDate"),
                "expectDate": payload.get("expectDate"),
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
