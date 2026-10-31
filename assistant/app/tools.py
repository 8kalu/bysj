"""工具集：Agent 唯一能对外部世界做事的入口。

约定：
- 每个工具 = 一份 JSON Schema（给模型看） + 一个 async 实现（真正执行）
- 所有 ERP 调用都透传用户 token，不持有超管权限
- 写操作只产出草稿（draft），不落库
"""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass
from datetime import date
from typing import Any, Awaitable, Callable

import httpx

from . import config, rag


@dataclass
class ToolContext:
    token: str
    user_id: int | None = None
    session_id: str = ""


class ToolError(Exception):
    """工具执行失败，会作为可读信息回给模型，而不是 500。"""


# ---------------------------------------------------------------- ERP HTTP

async def _erp_get(path: str, params: dict | None, ctx: ToolContext) -> dict:
    headers = {"Authorization": f"Bearer {ctx.token}", "clientid": config.ERP_CLIENT_ID}
    async with httpx.AsyncClient(base_url=config.ERP_BASE_URL, timeout=20) as client:
        resp = await client.get(path, params={k: v for k, v in (params or {}).items() if v is not None},
                                headers=headers)
    try:
        payload = resp.json()
    except Exception as exc:  # noqa: BLE001
        raise ToolError(f"ERP 返回非 JSON（HTTP {resp.status_code}）") from exc
    if payload.get("code") != 200:
        raise ToolError(payload.get("msg") or f"ERP 调用失败（{payload.get('code')}）")
    return payload.get("data") or {}


# ---------------------------------------------------------------- 知识库

async def search_docs(query: str, top_k: int = 5, ctx: ToolContext | None = None) -> dict:
    hits = rag.retriever.search(query, top_k or config.RAG_TOP_K)
    return {
        "query": query,
        "count": len(hits),
        "hits": [h.to_dict() for h in hits],
    }


async def get_doc_snippet(chunk_id: int, ctx: ToolContext | None = None) -> dict:
    row = rag.retriever.get_chunk(int(chunk_id))
    if not row:
        raise ToolError(f"未找到条款块 {chunk_id}")
    return row


# ---------------------------------------------------------------- 业务数据

async def query_purchase_orders(status: str | None = None,
                                supplier_id: int | None = None,
                                order_no: str | None = None,
                                page_size: int = 20,
                                ctx: ToolContext | None = None) -> dict:
    assert ctx is not None
    data = await _erp_get("/erp/po/list", {
        "pageNum": 1, "pageSize": min(page_size, 100),
        "status": status, "supplierId": supplier_id, "orderNo": order_no,
    }, ctx)
    rows = data.get("rows", [])
    return {"total": data.get("total", 0), "rows": rows}


async def query_order_detail(order_no: str, ctx: ToolContext | None = None) -> dict:
    assert ctx is not None
    data = await _erp_get("/erp/po/list", {"pageNum": 1, "pageSize": 1, "orderNo": order_no}, ctx)
    rows = data.get("rows", [])
    if not rows:
        raise ToolError(f"未找到订单 {order_no}")
    order = rows[0]
    items = await _erp_get(f"/erp/po/{order['id']}/items", None, ctx)
    return {"order": order, "items": items or []}


async def query_stock(item_code: str | None = None,
                      warehouse_id: int | None = None,
                      item_id: int | None = None,
                      ctx: ToolContext | None = None) -> dict:
    assert ctx is not None
    if item_id is None and item_code:
        items = await _erp_get("/erp/item/list", {"pageNum": 1, "pageSize": 1, "itemCode": item_code}, ctx)
        rows = items.get("rows", [])
        if not rows:
            raise ToolError(f"未找到物料 {item_code}")
        item_id = rows[0]["id"]
    data = await _erp_get("/erp/stock/list", {
        "pageNum": 1, "pageSize": 100, "itemId": item_id, "warehouseId": warehouse_id,
    }, ctx)
    return {"rows": data.get("rows", []), "total": data.get("total", 0)}


async def get_supplier_profile(supplier_name: str, ctx: ToolContext | None = None) -> dict:
    assert ctx is not None
    data = await _erp_get("/erp/supplier/list", {"pageNum": 1, "pageSize": 1, "supplierName": supplier_name}, ctx)
    rows = data.get("rows", [])
    if not rows:
        raise ToolError(f"未找到供应商 {supplier_name}")
    supplier = rows[0]
    orders = await _erp_get("/erp/po/list", {"pageNum": 1, "pageSize": 1, "supplierId": supplier["id"]}, ctx)
    return {"supplier": supplier, "order_count": orders.get("total", 0)}


async def get_kpi(metric: str, period: str = "", ctx: ToolContext | None = None) -> dict:
    """指标走 ERP 接口聚合，天然遵守数据权限（不直连库裸算）。"""
    assert ctx is not None
    if metric == "purchase_amount":
        data = await _erp_get("/erp/po/list", {"pageNum": 1, "pageSize": 100, "status": "1"}, ctx)
        rows = data.get("rows", [])
        total_amount = sum(float(r.get("totalAmount") or 0) for r in rows)
        return {"metric": metric, "period": period, "value": round(total_amount, 2),
                "unit": "CNY", "sample": len(rows), "note": "仅统计已审核订单"}

    if metric == "overdue_orders":
        data = await _erp_get("/erp/po/list", {"pageNum": 1, "pageSize": 100, "status": "2"}, ctx)
        rows = data.get("rows", [])
        today = date.today().isoformat()
        overdue = [r for r in rows if str(r.get("expectDate") or "")[:10] < today]
        return {"metric": metric, "period": period, "value": len(overdue),
                "unit": "单", "sample": len(rows), "note": "已审核且期望到货日早于今天"}

    raise ToolError(f"暂不支持的指标：{metric}")


# ---------------------------------------------------------------- 写操作（只出草稿）

_DRAFTS: dict[str, dict] = {}


async def create_po_draft(supplier_id: int,
                          items: list[dict],
                          order_date: str | None = None,
                          expect_date: str | None = None,
                          ctx: ToolContext | None = None) -> dict:
    """生成采购订单草稿：不落库，返回确认令牌，由前端二次确认后走 ERP 接口。"""
    assert ctx is not None
    if not items:
        raise ToolError("明细不能为空")

    suppliers = await _erp_get("/erp/supplier/list", {"pageNum": 1, "pageSize": 1, "supplierId": supplier_id}, ctx)
    sup_rows = suppliers.get("rows", [])
    if not sup_rows:
        raise ToolError(f"供应商不存在：{supplier_id}")
    supplier = sup_rows[0]

    normalized = []
    amount = 0.0
    for line in items:
        item_id = line.get("item_id")
        qty = float(line.get("qty") or 0)
        price = float(line.get("price") or 0)
        if qty <= 0:
            raise ToolError("明细数量必须大于 0")
        detail = await _erp_get("/erp/item/list", {"pageNum": 1, "pageSize": 1, "itemId": item_id}, ctx)
        item_rows = detail.get("rows", [])
        if not item_rows:
            raise ToolError(f"物料不存在：{item_id}")
        item = item_rows[0]
        line_amount = round(qty * price, 4)
        amount += line_amount
        normalized.append({
            "itemId": item["id"],
            "itemCode": item.get("itemCode"),
            "itemName": item.get("itemName"),
            "qty": qty,
            "price": price,
            "amount": line_amount,
            "expectDate": line.get("expect_date") or expect_date,
        })

    token = uuid.uuid4().hex
    draft = {
        "token": token,
        "created_at": time.time(),
        "expires_in": config.DRAFT_TTL_SECONDS,
        "supplierId": supplier["id"],
        "supplierName": supplier.get("supplierName"),
        "currency": supplier.get("currency") or "CNY",
        "orderDate": order_date or date.today().isoformat(),
        "expectDate": expect_date,
        "items": normalized,
        "totalAmount": round(amount, 4),
        "userId": ctx.user_id,
    }
    _DRAFTS[token] = draft
    _purge_expired()
    return draft


def take_draft(token: str) -> dict | None:
    """取出并校验令牌（一次性）。"""
    _purge_expired()
    return _DRAFTS.get(token)


def drop_draft(token: str) -> None:
    _DRAFTS.pop(token, None)


def _purge_expired() -> None:
    now = time.time()
    for key in [k for k, v in _DRAFTS.items() if now - v["created_at"] > v["expires_in"]]:
        _DRAFTS.pop(key, None)


# ---------------------------------------------------------------- 注册表

@dataclass
class Tool:
    name: str
    description: str
    parameters: dict
    handler: Callable[..., Awaitable[dict]]

    def schema(self) -> dict:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


TOOLS: dict[str, Tool] = {}


def _register(tool: Tool) -> None:
    TOOLS[tool.name] = tool


_register(Tool(
    name="search_docs",
    description=("检索公司制度、合同、产品手册等文档，返回条款级片段。"
                 "当用户问「制度怎么规定」「合同怎么约定」「有没有相关规定」时使用。"
                 "不要用它查业务单据数据。"),
    parameters={
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "检索词，用业务关键词，不要写成整句"},
            "top_k": {"type": "integer", "description": "返回条数，默认 5", "default": 5},
        },
        "required": ["query"],
    },
    handler=search_docs,
))

_register(Tool(
    name="get_doc_snippet",
    description="按条款块 ID 取原文完整片段，用于引用溯源或展开细节。ID 来自 search_docs 的结果。",
    parameters={
        "type": "object",
        "properties": {"chunk_id": {"type": "integer", "description": "条款块 ID"}},
        "required": ["chunk_id"],
    },
    handler=get_doc_snippet,
))

_register(Tool(
    name="query_purchase_orders",
    description=("查询采购订单列表。支持按状态、供应商、订单号过滤。"
                 "status 取值：0 草稿、1 已审核、2 部分入库、3 全部入库、4 已关闭。"
                 "回答「有哪些订单」「某供应商的订单」时使用。"),
    parameters={
        "type": "object",
        "properties": {
            "status": {"type": "string", "description": "订单状态，可选"},
            "supplier_id": {"type": "integer", "description": "供应商 ID，可选"},
            "order_no": {"type": "string", "description": "订单号，可选，支持模糊"},
            "page_size": {"type": "integer", "default": 20},
        },
    },
    handler=query_purchase_orders,
))

_register(Tool(
    name="query_order_detail",
    description="按订单号查询单张采购订单的表头与明细（含每行已入库数量）。回答「这张单到货了吗」时使用。",
    parameters={
        "type": "object",
        "properties": {"order_no": {"type": "string", "description": "完整或部分订单号"}},
        "required": ["order_no"],
    },
    handler=query_order_detail,
))

_register(Tool(
    name="query_stock",
    description="查询库存。可按物料编码或物料 ID、仓库过滤。回答「还有多少库存」时使用。",
    parameters={
        "type": "object",
        "properties": {
            "item_code": {"type": "string", "description": "物料编码，可选"},
            "item_id": {"type": "integer", "description": "物料 ID，可选"},
            "warehouse_id": {"type": "integer", "description": "仓库 ID，可选"},
        },
    },
    handler=query_stock,
))

_register(Tool(
    name="get_supplier_profile",
    description="按供应商名称查询供应商档案（等级、账期、币种、国家）与历史订单数。",
    parameters={
        "type": "object",
        "properties": {"supplier_name": {"type": "string", "description": "供应商名称，支持模糊"}},
        "required": ["supplier_name"],
    },
    handler=get_supplier_profile,
))

_register(Tool(
    name="get_kpi",
    description=("查询业务指标。目前支持：purchase_amount（已审核采购金额）、"
                 "overdue_orders（超期未入库单数）。指标走主数据接口聚合，自动遵守数据权限。"),
    parameters={
        "type": "object",
        "properties": {
            "metric": {"type": "string", "enum": ["purchase_amount", "overdue_orders"]},
            "period": {"type": "string", "description": "期间描述，如 2026-09，可选"},
        },
        "required": ["metric"],
    },
    handler=get_kpi,
))

_register(Tool(
    name="create_po_draft",
    description=("生成采购订单**草稿**。此工具不会落库，只返回可预览的草稿和确认令牌。"
                 "用户明确要求「帮我下单/开单/建采购单」时才使用，生成后必须让用户确认。"),
    parameters={
        "type": "object",
        "properties": {
            "supplier_id": {"type": "integer", "description": "供应商 ID"},
            "items": {
                "type": "array",
                "description": "明细行",
                "items": {
                    "type": "object",
                    "properties": {
                        "item_id": {"type": "integer"},
                        "qty": {"type": "number"},
                        "price": {"type": "number"},
                        "expect_date": {"type": "string"},
                    },
                    "required": ["item_id", "qty", "price"],
                },
            },
            "order_date": {"type": "string", "description": "下单日期 yyyy-MM-dd，可选"},
            "expect_date": {"type": "string", "description": "期望到货日期 yyyy-MM-dd，可选"},
        },
        "required": ["supplier_id", "items"],
    },
    handler=create_po_draft,
))


def schemas() -> list[dict]:
    return [t.schema() for t in TOOLS.values()]


async def dispatch(name: str, args: dict[str, Any], ctx: ToolContext) -> dict:
    tool = TOOLS.get(name)
    if not tool:
        raise ToolError(f"未知工具：{name}")
    return await tool.handler(**args, ctx=ctx)
