"""从本轮工具结果编排可核对的业务事实和条款摘录。"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation
import re
from unicodedata import normalize

from . import rag, tools


_TOPICS = (
    (("逾期交货", "迟延交付", "晚交", "交货延期"), ("逾期交货", "迟延交付", "交付与延期", "逾期交付")),
    (("质量异议", "品质异议", "质量争议"), ("质量异议", "质量问题")),
    (("起诉", "争议解决", "协商失败", "诉讼", "仲裁"), ("争议", "人民法院", "诉讼")),
    (("解除合同", "解除条款", "单方面解除", "单方解除"), ("解除权", "解除合同", "解除本合同")),
    (("验收", "差异单", "数量短缺"), ("差异单", "入库验收", "到货验收", "数量短缺")),
    (("审批", "报批", "批准"), ("审批", "请购")),
    (("准入", "准入资格", "进合格名录"), ("准入条件", "准入有效期", "申请准入")),
    (("分级", "等级待遇"), ("供应商分级", "分为 A、B、C", "战略合作伙伴")),
    (("比价", "报价"), ("比价", "供应商选择")),
    (("付款", "发票"), ("付款", "货款", "发票")),
    (("安全库存", "补货"), ("安全库存", "补货")),
)
_GENERIC_WORDS = re.compile(r"ERP|公司|现行|制度|合同|条款|规定|哪里|多少|采购|工作|年度|流程|请问|这单|该单|"
                            r"采购订单|采购单|告诉我|原文|文档|有没有|查询", re.I)


def select_excerpt(question: str, hits: list[dict]) -> list[dict]:
    """先验证主题相关性，再按标题、匹配词和全文分数排序。"""
    text = normalize("NFKC", question).casefold()
    topics = tuple(word.casefold() for cues, aliases in _TOPICS if any(cue in text for cue in cues) for word in aliases)
    terms = rag.query_terms(_GENERIC_WORDS.sub(" ", text))
    ranked = []
    for hit in hits:
        if hit["confidence"] != "strong":
            continue
        title = normalize("NFKC", hit.get("title") or "").casefold()
        body = normalize("NFKC", hit.get("snippet") or "").casefold()
        if topics:
            title_matches = sum(word in title for word in topics)
            coverage = sum(word in body for word in topics)
            if not (title_matches or coverage):
                continue
        else:
            title_matches = sum(term in title for term in terms)
            coverage = sum(term in title or term in body for term in terms)
            if coverage < 2 or (title_matches == 0 and coverage < 3):
                continue
        ranked.append(((title_matches, coverage, hit["matched_terms"], hit["score"]), hit))
    ranked.sort(key=lambda pair: pair[0], reverse=True)
    return [entry for _, entry in ranked]


def excerpt_reply(question: str, hit: dict, original: dict, scope: dict) -> str | None:
    """用仍有效的条款原文生成可核对的摘录。"""
    if hit["chunk_id"] != original["id"] or hit["doc_id"] != original["doc_id"]:
        return None
    if scope.get("doc_type") and scope["doc_type"] != original.get("doc_type"):
        return None
    title = original["doc_title"]
    if scope.get("doc_title") and normalize("NFKC", scope["doc_title"]).casefold() not in normalize("NFKC", title).casefold():
        return None
    body = (original.get("content") or "").strip()
    refreshed = {**hit, "snippet": body, "title": original.get("title")}
    if not body or not select_excerpt(question, [refreshed]):
        return None
    page = f"（第 {original['page_no']} 页）" if original.get("page_no") else ""
    if len(body) > 1200:
        # 长条款展示命中的原文位置，其余内容由条款原文入口承接。
        snippet = hit.get("snippet", "").strip("…")
        offset = body.find(snippet) if snippet else -1
        start = max(offset - 120, 0)
        quote = body[start:start + 1000]
        detail = "原文节选，可打开引用查看完整条件。"
    else:
        quote = body
        detail = "原文如下。"
    return f"《{title}》{original['clause_no']}{page}{detail}\n“{quote}”"


def _decimal(value) -> Decimal | None:
    if value is None or value == "":
        return None
    try:
        number = Decimal(str(value))
        return number if number.is_finite() else None
    except (ValueError, InvalidOperation):
        return None


def amount_text(value) -> str:
    number = _decimal(value)
    if number is None:
        return "未登记"
    exact = format(number, "f")
    if "." not in exact:
        return exact + ".00"
    whole, fraction = exact.split(".", 1)
    return f"{whole}.{fraction.rstrip('0').ljust(2, '0')}"


def quantity_text(value) -> str:
    number = _decimal(value)
    if number is None:
        return "未登记"
    exact = format(number, "f")
    return exact.rstrip("0").rstrip(".") if "." in exact else exact


def original_amount(row: dict) -> str:
    amount = amount_text(row.get("totalAmount"))
    if amount == "未登记":
        return amount
    currency = row.get("currency") or "币种未登记"
    return f"{currency} {amount}"


def stock_quantities(result: dict) -> list[str]:
    unit = result.get("unit")
    suffix = f" {unit}" if unit else ""
    exact = result.get("exactTotals") or result
    return [quantity_text(exact.get(key)) + suffix for key in ("qtyTotal", "lockedTotal", "availableTotal")]


def _order_examples(order_numbers: list[str]) -> str:
    return "其中包括 " + "、".join(order_numbers[:3]) + "。" if order_numbers else ""


def business_reply(name: str, payload: dict) -> str:
    if name == "get_kpi":
        if payload["metric"] == "purchase_amount":
            period = payload["period"] or "全部期间"
            return (f"下单期间为 {period}，已审核待入库的采购订单共 {payload['sample']} 张。"
                    f"按下单日期和当前账号可见范围统计，本位币金额合计 "
                    f"{amount_text(payload.get('valueExact', payload['value']))} 元人民币。")
        scope = f"截至 {payload['asOf']}，当前账号可见的已审核待入库采购单"
        count = payload["value"]
        if payload["truncated"]:
            return f"{scope}的部分数据中，已核对 {payload['sample']} 张并发现 {count} 张超期。完整单数待核对。"
        return f"{scope}中，期望到货日已过的有 {count} 张。{_order_examples(payload.get('orderNos') or [])}"

    if name == "query_order_detail":
        if payload["matchedBy"] == "fuzzy":
            candidates = "、".join(row["orderNo"] for row in payload["candidates"] if row.get("orderNo"))
            return f"未找到完全匹配的采购单。请从候选中核对完整单号。{candidates}"
        order = payload["order"]
        arrival = str(order.get("expectDate") or "")[:10] or "未填写"
        rate = quantity_text(order.get("exchangeRate"))
        base_amount = amount_text(order.get("amountBase"))
        base = f"{base_amount} 元人民币" if base_amount != "未登记" else base_amount
        return (f"ERP 采购单 {order['orderNo']} 当前为{order['statusLabel']}，期望到货 {arrival}。"
                f"原币金额 {original_amount(order)}，订单汇率 {rate}（原币兑人民币），本位币金额 {base}。")

    if name == "query_stock":
        item = payload.get("itemCode") or payload["item_id"]
        warehouse = f"在仓库 {payload['warehouse_id']}" if payload.get("warehouse_id") else "在当前账号可见仓库"
        if not payload["returned"]:
            return f"物料 {item} {warehouse}没有符合条件的库存记录。"
        qty, locked, available = stock_quantities(payload)
        scan = (f"只核对到 {payload['returned']} / {payload['total']} 条明细，以下是已返回明细的合计。"
                if payload["truncated"] else f"在当前账号可见范围内核对了 {payload['returned']} 条明细。")
        missing_unit = "" if payload.get("unit") else "当前未取得物料的计量单位。"
        return (f"物料 {item} {warehouse}的库存。{scan}"
                f"账面 {qty}，已锁定 {locked}，可用 {available}。{missing_unit}")

    if name == "query_purchase_orders":
        scopes = []
        if payload.get("supplierId"):
            scopes.append(f"供应商 ID {payload['supplierId']}")
        if payload.get("status"):
            scopes.append(f"{tools.status_label(payload['status'])}状态")
        if payload.get("orderNoFilter"):
            scopes.append(f"单号包含 {payload['orderNoFilter']}")
        if payload.get("asOf"):
            scopes.append(f"截至 {payload['asOf']} 已审核待入库且逾期")
        scope = "，".join(scopes) or "当前账号可见范围"
        if payload.get("scanIncomplete"):
            return (f"在{scope}中已核对 {payload['scanned']} / {payload['scanTotal']} 张订单，"
                    f"发现 {payload['total']} 张超期，完整单数待核对。")
        if payload["total"] == 0:
            return f"在{scope}中未查到符合条件的采购单。"
        examples = _order_examples([row["orderNo"] for row in payload["rows"] if row.get("orderNo")]) if payload.get("asOf") else ""
        return (f"在{scope}中查到 {payload['total']} 张采购单。{examples}"
                f"订单列表展示 {payload['returned']} 张，可用完整单号继续核对明细。")

    if name == "get_supplier_profile":
        supplier = payload["supplier"]
        currency = supplier.get("currency") or "未登记"
        days = supplier.get("paymentDays")
        billing = f"{days} 天" if days is not None else "未登记"
        count = payload.get("order_count")
        extra = f"当前账号可见的采购单共 {count} 张。" if count is not None else ""
        return f"ERP 供应商 {supplier['supplierName']}（ID {supplier['id']}）的结算币种为 {currency}，账期 {billing}。{extra}"

    if name == "create_po_draft":
        amount = amount_text(payload.get("totalAmount"))
        base = amount_text(payload.get("amountBase"))
        return (f"已为 {payload['supplierName']} 准备 {len(payload['items'])} 行采购草稿。"
                f"原币金额 {payload['currency']} {amount}，按汇率 {quantity_text(payload['exchangeRate'])} "
                f"折合 {base} 元人民币。请核对草稿后人工确认。")
    raise ValueError(f"没有工具回复格式 {name}")
