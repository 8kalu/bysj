"""工具集：Agent 唯一能对外部世界做事的入口。

约定：
- 每个工具 = 一份 JSON Schema（给模型看） + 一个 async 实现（真正执行）
- 所有 ERP 调用都透传用户 token，不持有超管权限
- 写操作只产出草稿（draft），不落库
"""
from __future__ import annotations

import asyncio
import math
import time
import uuid
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Awaitable, Callable
from zoneinfo import ZoneInfo

import httpx

from . import config, draft_store, rag

# 「全部/上个月」类指标要拉全量再算；500 在单用户数据量下够用。
# 超出时 note 会写「只回传前 N/M 条」，不让调用方误以为是全量。
_KPI_PAGE_SIZE = 500


def business_today() -> date:
    return datetime.now(ZoneInfo("Asia/Shanghai")).date()


def _day_of(value: Any) -> str:
    """取 YYYY-MM-DD。ERP 返回的是 '2026-11-11T00:00:00.000+08:00' 这类带时区串。"""
    return str(value or "")[:10]


# po_order.status：0 草稿 → 1 已审核 → 2 部分入库 → 3 全部入库 → 4 已关闭
PO_STATUS_LABELS = {
    "0": "草稿", "1": "已审核", "2": "部分入库", "3": "全部入库", "4": "已关闭",
}


def status_label(value) -> str:
    """状态码转中文。模型和用户都不该看到裸数字 0/1/2。"""
    key = "" if value is None else str(value)
    return PO_STATUS_LABELS.get(key, key)


def _with_label(row: dict) -> dict:
    """给订单行补 statusLabel，不覆盖原始 status 字段。"""
    return {**row, "statusLabel": status_label(row.get("status"))}


@dataclass
class ToolContext:
    token: str
    user_id: int | None = None
    session_id: str = ""
    audit_event_key: str | None = None


class ToolError(Exception):
    """工具执行失败，返回可读的业务信息。"""


class ExchangeRateRequired(ToolError):
    """外币草稿等待用户提供汇率。"""


# ---------------------------------------------------------------- ERP HTTP

async def _erp_get(path: str, params: dict | None, ctx: ToolContext) -> dict:
    headers = {"Authorization": f"Bearer {ctx.token}", "clientid": config.ERP_CLIENT_ID}
    # trust_env=False：本机 HTTP_PROXY 会拦截 127.0.0.1（2026-11-10 踩过），ERP 是本地服务
    async with httpx.AsyncClient(base_url=config.ERP_BASE_URL, timeout=20,
                                 trust_env=False) as client:
        resp = await client.get(path, params={k: v for k, v in (params or {}).items() if v is not None},
                                headers=headers)
    try:
        payload = resp.json()
    except Exception as exc:  # noqa: BLE001
        raise ToolError(f"ERP 返回非 JSON（HTTP {resp.status_code}）") from exc
    if payload.get("code") != 200:
        raise ToolError(payload.get("msg") or f"ERP 调用失败（{payload.get('code')}）")
    return payload.get("data") or {}


async def _erp_one(path: str, ctx: ToolContext) -> dict:
    """按主键取单条主数据。

    M2-06：列表接口的 supplierId / itemId 过滤参数实测不生效（会返回全表首行），
    改用 Controller 已有的 GET /erp/{supplier|item}/{id}，data=null 即判不存在。
    """
    data = await _erp_get(path, None, ctx)
    if not isinstance(data, dict) or not data.get("id"):
        raise ToolError(f"主数据不存在：{path}")
    return data


async def _resolve_item(code_or_id: str | int, ctx: ToolContext) -> dict:
    """物料解析：纯数字先当**主键 ID** 走精确端点，否则按编码查。

    实测（2026-11-11，M3-03 真机联调）：`/erp/item/list?itemCode=1000001` 返回 0 行——
    列表的 itemCode 只匹配编码（ITM0001），而用户口中「物料1000001」是主键 ID。
    当时工具直接按编码查，导致「库存多少」类问题全部查不到。
    """
    kw = str(code_or_id).strip()
    if kw.isdigit():
        try:
            return await _erp_one(f"/erp/item/{int(kw)}", ctx)
        except ToolError:
            pass  # 也可能是纯数字编码，继续走列表
    data = await _erp_get("/erp/item/list", {"pageNum": 1, "pageSize": 20, "itemCode": kw}, ctx)
    rows = data.get("rows") or []
    exact = [row for row in rows if str(row.get("itemCode") or "").casefold() == kw.casefold()]
    if len(exact) == 1:
        return exact[0]
    if exact:
        raise ToolError(f"多个物料匹配编码 {kw}，请提供物料 ID。")
    raise ToolError(f"未找到物料 {kw}，请核对完整编码或物料 ID。")


async def _resolve_supplier(keyword: str | int, ctx: ToolContext) -> dict:
    """供应商解析：纯数字先当主键 ID，否则依次按名称、编码模糊查。

    同样的实测结论：`supplierName=3000001` 查不到任何东西，用户给的编号是主键 ID。
    """
    kw = str(keyword).strip()
    if kw.isdigit():
        try:
            return await _erp_one(f"/erp/supplier/{int(kw)}", ctx)
        except ToolError:
            pass
    for field in ("supplierCode", "supplierName"):
        data = await _erp_get("/erp/supplier/list", {"pageNum": 1, "pageSize": 20, field: kw}, ctx)
        rows = data.get("rows") or []
        exact = [row for row in rows if str(row.get(field) or "").casefold() == kw.casefold()]
        if len(exact) == 1:
            return exact[0]
        if len(exact) > 1:
            raise ToolError("发现同名供应商，请提供供应商 ID 或完整编码。")
    raise ToolError(f"未找到供应商 {kw}，请核对完整名称、编码或 ID。")


# ---------------------------------------------------------------- 汇率口径（M2-06）

BASE_CURRENCY = "CNY"


def is_foreign(currency) -> bool:
    text = str(currency or "").strip()
    return bool(text) and text.upper() != BASE_CURRENCY


def normalize_rate(currency, rate, last_rate=None) -> float:
    """汇率采用 ERP 存储的六位小数口径。"""
    foreign = is_foreign(currency)
    if rate is None:
        if not foreign:
            return 1.0
        hint = f"，上次汇率 {last_rate} 可供参考" if last_rate else ""
        raise ExchangeRateRequired(f"供应商币种为 {currency}，请提供原币兑人民币汇率{hint}")
    try:
        value = Decimal(str(rate))
        if not value.is_finite() or value <= 0 or value >= Decimal("1e12"):
            raise InvalidOperation
        value = value.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ToolError("请输入有效且大于零的汇率") from exc
    if foreign and (value == 0 or value == 1):
        raise ToolError("外币订单的汇率必须大于零且不能为 1")
    if not foreign and value != 1:
        raise ToolError("人民币订单的汇率为 1")
    return float(value)


def line_amount(qty, price) -> Decimal:
    return (Decimal(str(qty)) * Decimal(str(price))).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def draft_amounts(items: list[dict], rate: float) -> tuple[Decimal, Decimal]:
    original = sum((line_amount(item["qty"], item["price"]) for item in items), Decimal(0))
    converted = (original * Decimal(str(rate))).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
    return original, converted


# ---------------------------------------------------------------- 知识库

async def search_docs(query: str, top_k: int = 5, ctx: ToolContext | None = None, *,
                      doc_type: str | None = None, doc_title: str | None = None) -> dict:
    hits = await asyncio.to_thread(rag.retriever.search, query, top_k or config.RAG_TOP_K,
                                   doc_type=doc_type, doc_title=doc_title)
    confidence = rag.confidence_of(hits)
    payload = {
        "query": query,
        "count": len(hits),
        "confidence": confidence,
        "hits": [h.to_dict() for h in hits],
    }
    if confidence == "none":
        payload["note"] = "知识库里没有检索到任何条款。请直接回答查不到，并说明缺什么资料；不要凭常识编造。"
    elif confidence == "weak":
        payload["note"] = ("返回的条款只是字面撞词（命中的查询词元少于 "
                           f"{config.RAG_MIN_MATCH_TERMS} 个），不是与问题的直接依据。"
                           "如果没有条款真正对得上，请回答查不到，不要引用这些条款作答。")
    return payload


async def get_doc_snippet(chunk_id: int, ctx: ToolContext | None = None) -> dict:
    row = await asyncio.to_thread(rag.retriever.get_chunk, int(chunk_id))
    if not row:
        raise ToolError(f"未找到条款块 {chunk_id}")
    return row


# ---------------------------------------------------------------- 业务数据

async def query_purchase_orders(status: str | None = None,
                                supplier_id: int | None = None,
                                order_no: str | None = None,
                                overdue_only: bool = False,
                                page_size: int = 20,
                                ctx: ToolContext | None = None) -> dict:
    """查询采购订单。

    M3-03 真机联调（2026-11-11）修掉的第三个「空样本」坑：
    默认只回传 20 条，而库里有 88 张已审核单；4 张真实逾期单**一张都不在前 20 条里**。
    模型若「先查列表再自己筛逾期」，会看到 20 张全没逾期，于是回答「没有逾期单」——
    和 `get_kpi(overdue_orders)` 的 status=2 是同一类错误：答案看着精确，其实基于残缺样本。

    因此：
    - 增加 `overdue_only`：服务端拉全量已审核单再按 expectDate 过滤，不让模型自己猜；
    - 一律回传 `total / returned / truncated`，并在 `note` 里明说「样本不全」，
      禁止模型把「前 N 条里没有」当成「不存在」。
    """
    assert ctx is not None
    limit = max(1, min(int(page_size or 20), 100))

    if overdue_only:
        data = await _erp_get("/erp/po/list", {
            "pageNum": 1, "pageSize": _KPI_PAGE_SIZE, "status": "1",
            "supplierId": supplier_id, "orderNo": order_no,
        }, ctx)
        all_rows = data.get("rows") or []
        today = business_today().isoformat()
        # 空 expectDate 必须跳过：`"" < today` 恒为 True（与 get_kpi 同因）
        matched = [r for r in all_rows
                   if _day_of(r.get("expectDate")) and _day_of(r.get("expectDate")) < today]
        rows = [_with_label(r) for r in matched[:limit]]
        scan_total = int(data.get("total") or 0)
        scan_incomplete = scan_total > len(all_rows)
        return {
            "total": len(matched),
            "returned": len(rows),
            "supplierId": supplier_id,
            "orderNoFilter": order_no,
            "truncated": scan_incomplete or len(matched) > len(rows),
            "scanned": len(all_rows),
            "scanTotal": scan_total,
            "scanIncomplete": scan_incomplete,
            "asOf": today,
            "rows": rows,
            "note": "口径为期望到货日早于核对日的已审核待入库采购单。",
        }

    data = await _erp_get("/erp/po/list", {
        "pageNum": 1, "pageSize": limit,
        "status": status, "supplierId": supplier_id, "orderNo": order_no,
    }, ctx)
    rows = [_with_label(r) for r in (data.get("rows") or [])]
    total = int(data.get("total") or 0)
    truncated = total > len(rows)
    result = {
        "total": total,
        "returned": len(rows),
        "status": status,
        "supplierId": supplier_id,
        "orderNoFilter": order_no,
        "truncated": truncated,
        "rows": rows,
    }
    if truncated:
        result["note"] = (f"接口共 {total} 条，只回传前 {len(rows)} 条（按接口默认排序，不是「最近的」）。"
                          "不要用「这 N 条里没有」推断「不存在」；要统计或找特定条件的单，"
                          "请提高 page_size，或改用 overdue_only / get_kpi 的口径。")
    return result


async def query_order_detail(order_no: str, ctx: ToolContext | None = None) -> dict:
    """按单号取订单 + 明细。

    M3-03 第三批排查（2026-11-11）修掉的「模糊命中当精确」坑：
    接口的 `orderNo` 是**模糊匹配**。传 `PO2026` 会命中任意一张 PO2026 开头的单，
    原实现直接把它当用户要的那张返回明细——用户问「PO2026123456 的明细」，
    可能拿到完全另一张单的明细，而且**没有任何提示**。
    现在：优先精确匹配；只能模糊命中时标 `matchedBy=fuzzy` 并回传候选清单，让模型先确认。
    """
    assert ctx is not None
    keyword = str(order_no).strip()
    data = await _erp_get("/erp/po/list", {"pageNum": 1, "pageSize": 5, "orderNo": keyword}, ctx)
    rows = data.get("rows") or []
    if not rows:
        raise ToolError(f"未找到订单 {order_no}")

    exact = next((r for r in rows if str(r.get("orderNo") or "").strip().upper() == keyword.upper()), None)
    if exact is None:
        return {
            "matchedBy": "fuzzy",
            "candidates": [{"orderNo": row.get("orderNo")} for row in rows],
            "note": f"当前输入 {keyword} 不一定对应候选中的订单，请给出完整单号。",
        }
    order = _with_label(exact)
    items = await _erp_get(f"/erp/po/{order['id']}/items", None, ctx) or []
    return {"order": order, "items": items, "matchedBy": "exact"}


async def query_stock(item_code: str | None = None,
                      warehouse_id: int | None = None,
                      item_id: int | None = None,
                      ctx: ToolContext | None = None) -> dict:
    """查库存（多仓明细 + 已算好的合计）。

    M3-03 第三批排查（2026-11-11）：原实现只把接口行原样丢给模型，
    而 `qty`/`lockedQty` 是**字符串**（'663.0000'），且多仓各一行。于是：
    - 模型要自己加总，加错一位数没人能发现；
    - 更有害的是**没人告诉它有「锁定」这回事**：物料 1000001 实测账面 2763、
      锁定 70、**可用 2693**。用户问「还有多少库存」时，报 2763 还是 2693 是两个答案。
    现在工具把 `qtyTotal / lockedTotal / availableTotal` 算好并写明口径，
    同时给分仓汇总，模型不需要（也不应该）自己做算术。
    """
    assert ctx is not None
    item = {}
    if item_id is None:
        if not item_code:
            raise ToolError("请提供物料 ID（如 1000001）或编码（如 ITM0001）")
        item = await _resolve_item(item_code, ctx)
        item_id = item["id"]
    else:
        try:
            item = await _erp_one(f"/erp/item/{item_id}", ctx)
        except ToolError:
            pass  # 库存查询权限可独立于物料档案权限授予。

    page_size = 100
    data = await _erp_get("/erp/stock/list", {
        "pageNum": 1, "pageSize": page_size, "itemId": item_id, "warehouseId": warehouse_id,
    }, ctx)
    rows = data.get("rows") or []
    total = int(data.get("total") or 0)

    totals = {"qtyTotal": Decimal(0), "lockedTotal": Decimal(0), "availableTotal": Decimal(0)}
    by_warehouse = []
    for row in rows:
        qty = Decimal(str(row.get("qty") or 0))
        locked = Decimal(str(row.get("lockedQty") or 0))
        available = qty - locked
        totals["qtyTotal"] += qty
        totals["lockedTotal"] += locked
        totals["availableTotal"] += available
        by_warehouse.append({
            "warehouseId": row.get("warehouseId"), "qty": float(qty),
            "lockedQty": float(locked), "available": float(available),
        })

    note = ("库存表没有符合条件的记录。" if not rows else
            "availableTotal 为账面减去锁定量的可用量合计。请使用汇总值，不要自己再加。")
    return {
        "item_id": item_id,
        "itemCode": item.get("itemCode") or item_code,
        "itemName": item.get("itemName"),
        "warehouse_id": warehouse_id,
        "unit": item.get("unit"),
        **{key: float(value) for key, value in totals.items()},
        "exactTotals": {key: format(value, "f") for key, value in totals.items()},
        "byWarehouse": by_warehouse,
        "returned": len(rows),
        "total": total,
        "truncated": total > len(rows),
        "rows": rows,
        "note": note,
    }


async def get_supplier_profile(keyword: str | None = None,
                               supplier_id: int | None = None,
                               supplier_name: str | None = None,
                               ctx: ToolContext | None = None) -> dict:
    assert ctx is not None
    # supplier_name 是 M2 时期的旧参数名，保留兼容（scripts 里有调用）
    keyword = keyword or supplier_name
    if supplier_id is not None:
        supplier = await _erp_one(f"/erp/supplier/{supplier_id}", ctx)
    elif keyword:
        supplier = await _resolve_supplier(keyword, ctx)
    else:
        raise ToolError("请提供供应商 ID（如 3000001）或名称/编码（如 供应商001 / SUP001）")
    try:
        orders = await _erp_get("/erp/po/list", {"pageNum": 1, "pageSize": 1, "supplierId": supplier["id"]}, ctx)
    except ToolError:
        orders = {}
    return {"supplier": supplier, "order_count": orders.get("total")}


async def get_kpi(metric: str, period: str = "", ctx: ToolContext | None = None) -> dict:
    """业务指标走 ERP 接口，沿用当前用户的数据权限。"""
    assert ctx is not None
    if metric == "purchase_amount":
        period = period.strip()
        data = await _erp_get("/erp/po/approved-amount", {"period": period or None}, ctx)
        value = Decimal(str(data["amountBase"])).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        note = "仅统计已审核待入库订单的人民币金额"
        if period:
            note += f"，下单日期在 {period}"
        return {"metric": metric, "period": period, "value": float(value), "valueExact": format(value, "f"),
                "unit": "CNY", "sample": int(data["orderCount"]), "note": note}

    if metric == "overdue_orders":
        data = await _erp_get("/erp/po/list",
                              {"pageNum": 1, "pageSize": _KPI_PAGE_SIZE, "status": "1"}, ctx)
        rows = data.get("rows", [])
        today = business_today().isoformat()
        overdue = []
        for r in rows:
            expect = _day_of(r.get("expectDate"))
            # 空 expectDate 必须跳过：`"" < today` 恒为 True，会把没填到货日的单全判成逾期
            # （2026-11-11 实测：已审核 95 张里 82 张空值，一度被算成 74 单逾期，真值 4 单）
            if expect and expect < today:
                overdue.append(r)
        total = int(data.get("total") or 0)
        note = "已审核（status=1）且期望到货日早于今天、尚未入库"
        if total > len(rows):
            note += f"；接口只回传前 {len(rows)}/{total} 条，逾期单数可能偏低"
        if len(overdue) > 20:
            note += f"；orderNos 只列前 20 个（共 {len(overdue)} 单）"
        return {"metric": metric, "period": period, "value": len(overdue),
                "unit": "单",
                "sample": len(rows),
                "asOf": today,
                "truncated": total > len(rows),
                "orderNos": [r.get("orderNo") for r in overdue][:20],
                "note": note}

    raise ToolError(f"暂不支持的指标：{metric}")


# ---------------------------------------------------------------- 写操作（只出草稿）
# M3-01：草稿不再存进程内存，统一走 draft_store（Redis + TTL），助理重启不丢。

async def _last_rate(supplier_id: int, ctx: ToolContext) -> float | None:
    """带出该供应商上次用过的外币汇率（仅作建议值，不自动采用）。"""
    try:
        data = await _erp_get("/erp/po/list",
                              {"pageNum": 1, "pageSize": 5, "supplierId": supplier_id}, ctx)
    except ToolError:
        return None
    for row in data.get("rows") or []:
        try:
            value = float(row.get("exchangeRate"))
        except (TypeError, ValueError):
            continue
        if is_foreign(row.get("currency")) and value > 0 and value != 1:
            return value
    return None


async def create_po_draft(supplier_id: int,
                          items: list[dict],
                          order_date: str | None = None,
                          expect_date: str | None = None,
                          exchange_rate: float | None = None,
                          ctx: ToolContext | None = None) -> dict:
    """生成采购订单草稿：不落库，返回确认令牌，由前端二次确认后走 ERP 接口。

    M2-06：供应商/物料改用按主键精确端点；外币供应商必须显式给汇率。
    """
    assert ctx is not None
    if not items:
        raise ToolError("明细不能为空")
    dates = [("下单日期", order_date), ("期望到货日期", expect_date)]
    dates.extend(("明细期望到货日期", line.get("expect_date")) for line in items)
    for label, value in dates:
        if value:
            try:
                parsed = date.fromisoformat(value)
            except (ValueError, TypeError) as exc:
                raise ToolError(f"{label}应为有效的 YYYY-MM-DD 日期。") from exc
            if parsed.isoformat() != value:
                raise ToolError(f"{label}应为有效的 YYYY-MM-DD 日期。")

    supplier = await _erp_one(f"/erp/supplier/{supplier_id}", ctx)
    currency = supplier.get("currency")
    if not currency:
        raise ToolError("供应商档案没有登记结算币种，请补齐后生成草稿。")
    last_rate = await _last_rate(supplier_id, ctx)
    normalized = []
    for line in items:
        raw_item = line.get("item_id")
        try:
            qty = float(line.get("qty") or 0)
            price = float(line.get("price") or 0)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ToolError("明细数量和单价应为数字") from exc
        if raw_item in (None, ""):
            raise ToolError("明细缺少物料：请给出物料主键 ID（如 1000001）或编码（如 ITM0001）")
        if not math.isfinite(qty) or qty <= 0:
            raise ToolError("明细数量必须大于 0")
        if line.get("price") in (None, ""):
            # 缺单价时若静默按 0 建草稿，会生成一张金额为 0 的单，比报错更危险
            raise ToolError("明细缺少单价 price：请先向用户确认单价，不要用 0 代替")
        if not math.isfinite(price) or price <= 0:
            raise ToolError("明细单价必须大于 0")
        # M3-03：模型可能传主键 ID（1000001）也可能传编码（ITM0001），统一解析
        item = await _resolve_item(raw_item, ctx)
        normalized.append({
            "itemId": item["id"],
            "itemCode": item.get("itemCode"),
            "itemName": item.get("itemName"),
            "qty": qty,
            "price": price,
            "amount": float(line_amount(qty, price)),
            "expectDate": line.get("expect_date") or expect_date,
        })

    rate = normalize_rate(currency, exchange_rate, last_rate)
    amount, amount_base = draft_amounts(normalized, rate)
    token = uuid.uuid4().hex
    draft = {
        "token": token,
        "created_at": time.time(),
        "expires_in": config.DRAFT_TTL_SECONDS,
        "supplierId": supplier["id"],
        "supplierName": supplier.get("supplierName"),
        "currency": currency,
        "exchangeRate": rate,
        "amountBase": float(amount_base),
        "lastRate": last_rate,
        "orderDate": order_date or business_today().isoformat(),
        "expectDate": expect_date,
        "items": normalized,
        "totalAmount": float(amount),
        "userId": ctx.user_id,
        "sessionId": ctx.session_id,
        "auditEventKey": ctx.audit_event_key,
    }
    # fail-closed：Redis 不可用时直接报错，不静默降级回内存
    try:
        draft_store.save(token, draft)
    except draft_store.DraftStoreError as exc:
        raise ToolError(str(exc)) from exc
    return draft


def take_draft(token: str) -> dict | None:
    """读取草稿（不消费）。TTL 由 Redis 负责，过期自动返回 None。"""
    try:
        return draft_store.get(token)
    except draft_store.DraftStoreError as exc:
        raise ToolError(str(exc)) from exc


def drop_draft(token: str) -> None:
    """确认成功后删除；失败必须抛错，避免草稿被重复确认。"""
    try:
        draft_store.delete(token)
    except draft_store.DraftStoreError as exc:
        raise ToolError(str(exc)) from exc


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
                 "回答「有哪些订单」「某供应商的订单」时使用。"
                 "问「超期未入库/过了到货日还没到」时**必须**用 overdue_only=true，"
                 "不要自己拿列表前 20 条去筛日期——样本可能不全，会答成「没有逾期单」。"),
    parameters={
        "type": "object",
        "properties": {
            "status": {"type": "string", "description": "订单状态，可选"},
            "supplier_id": {"type": "integer", "description": "供应商 ID，可选"},
            "order_no": {"type": "string", "description": "订单号，可选，支持模糊"},
            "overdue_only": {
                "type": "boolean",
                "default": False,
                "description": "仅返回「已审核且期望到货日早于今天」的逾期单，服务端全量扫描后过滤",
            },
            "page_size": {"type": "integer", "default": 20},
        },
    },
    handler=query_purchase_orders,
))

_register(Tool(
    name="query_order_detail",
    description=("按订单号查询单张采购订单的表头与明细（含每行已入库数量）。回答「这张单到货了吗」时使用。"
                 "订单号是模糊匹配：返回 matchedBy=fuzzy 时说明没精确命中，"
                 "必须先把候选单号给用户确认，不能把候选第一张的明细当成用户要的那张。"),
    parameters={
        "type": "object",
        "properties": {"order_no": {"type": "string",
                                    "description": "订单号，越完整越好；模糊匹配会返回候选清单"}},
        "required": ["order_no"],
    },
    handler=query_order_detail,
))

_register(Tool(
    name="query_stock",
    description=("查询库存。可按物料编码（ITM0001）或物料主键 ID（1000001）、仓库过滤。"
                 "用户说「物料1000001」时那是主键 ID，直接传 item_id。"
                 "返回值已含口径合计：qtyTotal 账面、lockedTotal 已锁定、availableTotal 可用"
                 "（= 账面 − 锁定），另有 byWarehouse 分仓明细。"
                 "回答「还有多少库存」时把账面与可用都说明，不要自己把 rows 再加一遍。"),
    parameters={
        "type": "object",
        "properties": {
            "item_code": {"type": "string", "description": "物料编码或主键 ID，如 ITM0001 或 1000001"},
            "item_id": {"type": "integer", "description": "物料主键 ID（纯数字），如 1000001"},
            "warehouse_id": {"type": "integer", "description": "仓库 ID，可选"},
        },
    },
    handler=query_stock,
))

_register(Tool(
    name="get_supplier_profile",
    description=("按供应商名称、编码（SUP001）或主键 ID（3000001）查询档案"
                 "（等级、账期、币种、国家）与历史订单数。"),
    parameters={
        "type": "object",
        "properties": {
            "keyword": {"type": "string", "description": "供应商名称或编码，如 供应商001、SUP001"},
            "supplier_id": {"type": "integer", "description": "供应商主键 ID（纯数字），如 3000001"},
        },
        "required": [],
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
                 "用户明确要求「帮我下单/开单/建采购单」时才使用，生成后必须让用户确认。"
                 "供应商为外币币种时，必须先向用户询问汇率并传入 exchange_rate（不能为 1）；"
                 "草稿会返回 lastRate 作为参考值，但不得自动采用。"),
    parameters={
        "type": "object",
        "properties": {
            "supplier_id": {"type": "integer", "description": "供应商 ID"},
            "items": {
                "type": "array",
                "description": "明细行；price 必填且必须大于 0，缺单价要先问用户，不要用 0 代替",
                "items": {
                    "type": "object",
                    "properties": {
                        "item_id": {
                            "type": "integer",
                            "description": "物料主键 ID（如 1000001）；也可传编码字符串（如 ITM0001）",
                        },
                        "qty": {"type": "number"},
                        "price": {"type": "number", "description": "含税单价，必须大于 0"},
                        "expect_date": {"type": "string"},
                    },
                    "required": ["item_id", "qty", "price"],
                },
            },
            "order_date": {"type": "string", "description": "下单日期 yyyy-MM-dd，可选"},
            "expect_date": {"type": "string", "description": "期望到货日期 yyyy-MM-dd，可选"},
            "exchange_rate": {
                "type": "number",
                "description": "原币兑 CNY 汇率；外币供应商必填且不能为 0 或 1，CNY 供应商可省略（自动为 1）",
            },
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
