"""LLM 接入：DeepSeek（OpenAI 兼容）。

没有配置 API Key 时进入模拟模式。有限格式的演示问题使用真实工具和演示数据库。
"""
from __future__ import annotations

import json
import re

import httpx

from . import config


async def chat(messages: list[dict], tools: list[dict] | None = None) -> dict:
    """统一返回 {content, tool_calls:[{id,name,arguments}], usage}。"""
    if not config.llm_enabled():
        return _mock_chat(messages)

    payload: dict = {
        "model": config.DEEPSEEK_MODEL,
        "messages": messages,
        "temperature": 0.2,
    }
    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = "auto"

    async with httpx.AsyncClient(base_url=config.DEEPSEEK_BASE_URL, timeout=config.LLM_TIMEOUT) as client:
        resp = await client.post(
            "/chat/completions",
            json=payload,
            headers={"Authorization": f"Bearer {config.DEEPSEEK_API_KEY}"},
        )
    resp.raise_for_status()
    body = resp.json()
    message = body["choices"][0]["message"]
    return {
        "content": message.get("content"),
        "tool_calls": [
            {
                "id": call["id"],
                "name": call["function"]["name"],
                "arguments": _loads(call["function"].get("arguments") or "{}"),
            }
            for call in (message.get("tool_calls") or [])
        ],
        "usage": body.get("usage", {}),
        "mock": False,
    }


def _loads(raw: str) -> dict:
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {}


# ---------------------------------------------------------------- mock

# 演示模式只解析几类明确格式，仍通过真实 ERP 工具读取演示数据或生成草稿。
_DRAFT = re.compile(
    r"(?:生成采购草稿|建采购单)[^\d]*供应商\s*(\d+)[^\d]*物料\s*(\d+)"
    r"[^\d]*数量\s*(\d+(?:\.\d+)?)[^\d]*单价\s*(\d+(?:\.\d+)?)"
)
_RATE = re.compile(r"汇率(?:是|为|[:：])?\s*(\d+(?:\.\d+)?)")


def _mock_reply(content: str) -> dict:
    return {"content": "（模拟模式）" + content, "tool_calls": [],
            "usage": {"prompt_tokens": 0, "completion_tokens": 0}, "mock": True}


def _mock_call(name: str, args: dict) -> dict:
    return {"content": None, "tool_calls": [{"id": "mock-call-1", "name": name, "arguments": args}],
            "usage": {"prompt_tokens": 0, "completion_tokens": 0}, "mock": True}


def _mock_chat(messages: list[dict]) -> dict:
    last_user_index = max(i for i, msg in enumerate(messages) if msg.get("role") == "user")
    text = messages[last_user_index]["content"].strip()
    previous = messages[:last_user_index]
    tool_result = next((m for m in reversed(messages[last_user_index + 1:]) if m.get("role") == "tool"), None)
    if tool_result:
        data = _loads(tool_result.get("content") or "{}")
        if data.get("error"):
            return _mock_reply(data["error"])
        if "totalAmount" in data and "items" in data and "supplierName" in data:
            return _mock_reply(
                f"已为{data['supplierName']}生成待确认草稿，原币 {data['currency']} {data['totalAmount']:.2f}，"
                f"折合人民币 ¥{data['amountBase']:.2f}。请核对右侧草稿后确认。"
            )
        if "qtyTotal" in data:
            if not data.get("returned"):
                return _mock_reply("没有找到该物料的库存记录。")
            return _mock_reply(f"账面 {data['qtyTotal']:g}，已锁定 {data['lockedTotal']:g}，可用 {data['availableTotal']:g}。")
        if "metric" in data:
            return _mock_reply(f"{data['note']}，结果为 {data['value']:g} {data['unit']}。")
        if "orderNos" in data or ("rows" in data and "total" in data):
            return _mock_reply(f"本次查询共返回 {data.get('returned', 0)} 张采购单，详见会话产物。")
        if "order" in data and data.get("matchedBy") == "exact":
            order = data["order"]
            return _mock_reply(f"采购单 {order['orderNo']} 当前为{order['statusLabel']}，明细见会话产物。")
        if data.get("matchedBy") == "fuzzy":
            return _mock_reply("请选择会话产物中列出的完整采购单号。")
        if data.get("hits"):
            hits = data["hits"]
            preferred = "合同" if "合同" in text and "制度" not in text else ""
            if "逾期交货" in text or "迟延交付" in text:
                hits = [item for item in hits if any(term in item["title"] + item["snippet"]
                        for term in ("逾期交货", "迟延交付", "交付与延期"))]
            if not hits:
                return _mock_reply("当前知识库未找到直接依据。")
            hit = next((item for item in hits if preferred and preferred in item["doc_title"]), hits[0])
            return _mock_reply(f"《{hit['doc_title']}》{hit['clause_no']}\n{hit['snippet']} [#{hit['chunk_id']}]")
        return _mock_reply("当前知识库未找到直接依据。")

    draft = _DRAFT.search(text)
    rate = _RATE.search(text)
    if rate and not draft and previous and previous[-1].get("role") == "assistant":
        if "请提供原币兑人民币汇率" in (previous[-1].get("content") or ""):
            for prior in reversed(previous):
                if prior.get("role") == "user":
                    draft = _DRAFT.search(prior.get("content") or "")
                    if draft:
                        break
    if draft:
        supplier, item, qty, price = draft.groups()
        args = {"supplier_id": int(supplier),
                "items": [{"item_id": int(item), "qty": float(qty), "price": float(price)}]}
        if rate:
            args["exchange_rate"] = float(rate.group(1))
        return _mock_call("create_po_draft", args)

    order = re.search(r"PO[0-9]{8,}", text, re.I)
    if order and ("订单" in text or "采购单" in text or "明细" in text):
        return _mock_call("query_order_detail", {"order_no": order[0].upper()})
    if "采购" in text and ("金额" in text or "总额" in text):
        month = re.search(r"(20\d{2})(?:年|-)(0?[1-9]|1[0-2])(?:月|\b)", text)
        period = f"{month[1]}-{int(month[2]):02d}" if month else ""
        return _mock_call("get_kpi", {"metric": "purchase_amount", "period": period})
    item = re.search(r"(?:物料\s*)?(ITM\d{4}|100\d{4})", text, re.I)
    if item and "库存" in text:
        value = item[1].upper()
        return _mock_call("query_stock", {"item_id": int(value)} if value.isdigit() else {"item_code": value})
    if "超期" in text and ("采购" in text or "入库" in text):
        return _mock_call("query_purchase_orders", {"overdue_only": True})
    return _mock_call("search_docs", {"query": text[:160], "top_k": 5})
