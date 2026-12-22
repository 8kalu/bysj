"""为明确的业务问题选择证据来源，保留可解释的追问与取数范围。"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
import re
from unicodedata import normalize


Call = tuple[str, dict]
_ORDER = re.compile(r"(?<![A-Za-z0-9])PO\d{4,}(?![A-Za-z0-9])", re.I)
_ORDER_FOLLOWUP = re.compile(r"(?:那|这|该|上一)(?:张|笔|个)?(?:采购)?(?:订单|单据|单)|(?:这|那)张(?:的|呢)|它的(?:原币|汇率|到货|状态|金额)")
_ITEM = re.compile(r"(?:物料(?:主键|编号|编码|ID)?\s*[:：]?\s*(\d{4,})|\b(ITM[\w-]+))", re.I)
_SUPPLIER = re.compile(r"供应商(?:主键|编号|编码|ID)?\s*[:：]?\s*(\d{4,})", re.I)
_SUPPLIER_CODE = re.compile(r"\bSUP\d+\b", re.I)
_WAREHOUSE = re.compile(r"仓库(?:主键|编号|ID)?\s*[:：]?\s*(\d{4,})", re.I)
_NUMBER_END = r"(?![\d.%eE]|,\d|\s*(?:和|或|至|到|~|/|[-—])\s*\d)"
_RATE = re.compile(r"汇率\s*(?:为|是|按)?\s*[:：=]?\s*([+-]?\d+(?:\.\d+)?)" + _NUMBER_END)
_RATE_REPLY = re.compile(r"(?:原币兑人民币|美元兑人民币)?汇率\s*(?:是|为|按)?\s*[:：=]?\s*[+-]?\d+(?:\.\d+)?[。！!\s]*")
_DRAFT_INTENT = re.compile(r"(?:生成|创建|新建|建|开|做).{0,10}(?:采购草稿|采购订单|采购单|草稿)|(?:请|帮我|请帮我)下单|给供应商.{0,28}下.{0,36}采购(?:订单|单)")
_DRAFT_LINE = re.compile(
    r"物料(?:编码|编号|ID)?\s*[:：]?\s*(\d+|[A-Za-z][\w-]*)[^0-9]*?"
    r"数量\s*[:：]?\s*([+-]?\d+(?:\.\d+)?)" + _NUMBER_END + r"[^0-9]*?单价\s*[:：]?\s*([+-]?\d+(?:\.\d+)?)" + _NUMBER_END,
    re.I,
)
_POLICY = re.compile(r"合同|制度|条款|手册|规定|规程|谁(?:来)?审批|由谁.{0,4}审批|要不要.{0,8}审批|需要.{0,8}审批|审批权限|审批阈值")
_EXTERN = re.compile(
    r"天气|气温|股价|球赛比分|航班实时|市场.{0,5}汇率|汇率.{0,5}(?:实时|市价)|"
    r"(?:实时|今天|今日|现在|最新).{0,22}汇率|当前.{0,5}报价"
)
_WAREHOUSE_DETAIL = re.compile(r"(?:在|限定|只查|指定).{0,16}(?:仓库|仓中|仓里)|仓库\s*[A-Za-z]|[\u4e00-\u9fa5](?:中心仓|分仓)|(?:这|那|该)个?仓库")
_ORDER_STATES = {"草稿": "0", "已审核待入库": "1", "已审核": "1", "部分入库": "2", "全部入库": "3", "已关闭": "4"}
_TIME_FILTER = re.compile(r"(?:今|去|明)年|(?:本|上|下)个?月|本周|当天|昨天|今日|今天|昨日|上周|季度|半年|近.{0,5}(?:天|日|周|月|年)|20\d{2}年|\d{1,2}月|\d{4}-\d{2}-\d{2}|截至|至今|起止")


@dataclass(frozen=True)
class Plan:
    kind: str
    calls: tuple[Call, ...] = ()
    message: str = ""
    planner_tools: frozenset[str] = field(default_factory=frozenset)
    order_refs: tuple[str, ...] | None = None
    item_scope: bool = False
    supplier_scope: bool = False


def document_calls(question: str) -> tuple[Call, ...]:
    """用户点名文件时按文件取证，涉及多份资料时分别核对。"""
    titles = tuple(dict.fromkeys(title.strip() for title in re.findall(r"《([^》]{1,200})》", question) if title.strip()))
    query = re.sub(r"《[^》]+》", " ", question).strip() or question
    if re.search(r"供应商.*(?:A级|B级|C级).*(?:待遇|区别|分级)", query, re.I):
        query += " 供应商分级"
    if titles:
        return tuple(("search_docs", {"query": query, "doc_title": title}) for title in titles)
    contract_subject = re.sub(r"解除合同|合同总金额|合同总额", " ", question)
    contract = bool(re.search(r"合同|甲方|乙方", contract_subject))
    policy = "制度" in question
    if contract and policy:
        return tuple(("search_docs", {"query": query, "doc_type": kind}) for kind in ("制度", "合同"))
    if contract:
        return (("search_docs", {"query": query, "doc_type": "合同"}),)
    if policy:
        return (("search_docs", {"query": query, "doc_type": "制度"}),)
    return (("search_docs", {"query": query}),)


def explicit_rate(question: str) -> str | None:
    values = set(_RATE.findall(normalize("NFKC", question)))
    return next(iter(values)) if len(values) == 1 else None


def is_rate_reply(question: str) -> bool:
    return bool(_RATE_REPLY.fullmatch(normalize("NFKC", question).strip()))


def _period(question: str, today: date) -> str | None:
    """空串表示全部期间，None 表示需要先确认时间口径。"""
    months = re.findall(r"(?<!\d)(20\d{2})(?:\s*年\s*|[-/])(0?[1-9]|1[0-2])(?:\s*月|(?!\d))", question)
    range_or_day = re.search(r"周|季度|昨天|今天|昨日|今日|近.{0,5}(?:天|日|月|年)|"
                             r"\d{1,2}\s*[日号]|\d{4}-\d{2}-\d{2}|截至|至今|起止", question)
    current = bool(re.search(r"本月|这个月|当月", question))
    previous = bool(re.search(r"上\s*(?:个)?月", question))
    if (range_or_day or len(months) + current + previous > 1
            or re.search(r"今年|去年|明年|上半年|下半年|下个?月", question)):
        return None
    if months:
        year, month = months[0]
        return f"{year}-{int(month):02d}"
    if current:
        return today.strftime("%Y-%m")
    if previous:
        return (today.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
    if re.search(r"20\d{2}年|\d+月|月份|年度|最近|之前|以上|之后", question):
        return None
    return ""


def _draft_plan(question: str, memory: dict) -> Plan | None:
    if is_rate_reply(question):
        if memory.get("pendingDraft"):
            return Plan("draft", (("create_po_draft", {**memory["pendingDraft"], "exchange_rate": explicit_rate(question)}),))
        return Plan("clarify", message="当前会话没有等待汇率的采购草稿。请同时提供供应商和采购明细。")
    how_to = re.search(r"(?:如何|怎么|怎样).{0,10}(?:新建|创建|生成|下单)", question)
    if not _DRAFT_INTENT.search(question) or how_to or re.search(r"(?:不要|别|暂不|不用).{0,10}(?:建|生成|下单)", question):
        return None
    rate = explicit_rate(question)
    if "汇率" in question and (rate is None or re.search(r"(?:人民币|CNY)\s*(?:兑|换算成)\s*(?!人民币|CNY)", question, re.I)):
        return Plan("clarify", message="请给出本张采购草稿使用的一个原币兑人民币汇率。")
    supplier = _SUPPLIER.search(question)
    items = []
    for match in _DRAFT_LINE.finditer(question):
        item, qty, price = match.groups()
        items.append({"item_id": int(item) if item.isdigit() else item, "qty": qty, "price": price})
    arrivals = re.findall(r"(?:期望到货(?:日|日期)?|到货日期)\s*[:：]?\s*(\d{4}-\d{2}-\d{2})", question)
    order_dates = re.findall(r"下单日期\s*[:：]?\s*(\d{4}-\d{2}-\d{2})", question)
    if (supplier and len(_SUPPLIER.findall(question)) == 1 and 0 < len(items) <= 20
            and all(question.count(label) == len(items) for label in ("物料", "数量", "单价"))
            and len(arrivals) <= 1 and len(order_dates) <= 1
            and ("到货" not in question or arrivals) and ("下单日期" not in question or order_dates)):
        values = {"supplier_id": int(supplier[1]), "items": items}
        if rate is not None:
            values["exchange_rate"] = rate
        if arrivals:
            values["expect_date"] = arrivals[0]
        if order_dates:
            values["order_date"] = order_dates[0]
        return Plan("draft", (("create_po_draft", values),))
    message = "请补齐供应商 ID 和每行明细的物料 ID 或编码、数量及单价。整单到货日可用 YYYY-MM-DD 指定。"
    if supplier and len(_SUPPLIER.findall(question)) == 1:
        return Plan("draft_details", (("get_supplier_profile", {"supplier_id": int(supplier[1])}),), message, supplier_scope=True)
    return Plan("clarify", message=message)


def _order_list_args(question: str) -> dict | None:
    """列表只能表达现有 ERP 接口支持的状态和当前可见范围。"""
    statuses = {value for word, value in _ORDER_STATES.items() if word in question}
    if (len(statuses) > 1 or _TIME_FILTER.search(question)
            or re.search(r"从未|未审核|[未没]关闭|不含|排除|状态[^是为]以外|仓库|币种|[未没]验收", question)):
        return None
    if re.search(r"未入库|没入库|待入库", question) and statuses != {"1"}:
        return None
    return {"status": statuses.pop()} if statuses else {}


def route(question: str, memory: dict, today: date) -> Plan:
    text = normalize("NFKC", question).strip()
    policy = bool(_POLICY.search(text) or re.search(r"供应商.{0,8}准入|质量异议|比价.{0,6}(?:几家|几份)|"
                                                   r"验收.{0,20}差异单|安全库存|补货|违约金|逾期.{0,10}(?:怎么办|如何处理|怎么处理)", text))
    recorded_rate = (bool(_ORDER.search(text) or _ORDER_FOLLOWUP.search(text))
                     and not re.search(r"市场|实时|行情|现价", text))
    if _EXTERN.search(text) and not recorded_rate and ("汇率" in text or not policy):
        if "汇率" in text:
            message = "工作台没有实时外汇行情数据。提供采购单号后，可以核对该订单录入的汇率。"
        else:
            message = "当前工作台没有这项外部实时数据，暂时无法核实。"
        return Plan("outside", message=message)

    draft = _draft_plan(text, memory)
    if draft:
        return draft
    if re.fullmatch(r"(?:你好|您好|嗨|谢谢|多谢|你能做什么)[！!。?？\s]*", text):
        return Plan("help", message="可以核对采购单、库存、采购金额或制度条款。也可以提供供应商和明细，生成待确认的采购草稿。")

    orders = tuple(dict.fromkeys(number.upper() for number in _ORDER.findall(text)))
    if not orders and _ORDER_FOLLOWUP.search(text):
        previous = tuple(memory.get("orderNumbers") or ())
        if len(previous) != 1:
            hint = "本轮需要核对哪张采购单？请提供完整单号。"
            if previous:
                hint += " 最近核对过 " + "、".join(previous) + "。"
            return Plan("clarify", message=hint)
        orders = previous
    if orders:
        calls = tuple(("query_order_detail", {"order_no": number}) for number in orders)
        if policy:
            return Plan("mixed", calls + document_calls(_ORDER.sub("", text).strip()), order_refs=orders)
        return Plan("erp", calls, order_refs=orders)

    if policy:
        return Plan("documents", document_calls(text))

    if "库存" in text or ("还有" in text and "可用" in text):
        if _TIME_FILTER.search(text) or re.search(r"历史|变动量|变化|流水|趋势", text):
            return Plan("clarify", message="工作台可核对当前库存余额。历史库存与变动请在库存流水中按日期查询。")
        items = _ITEM.findall(text)
        item = _ITEM.search(text)
        if len(set(items)) > 1 or len(set(_WAREHOUSE.findall(text))) > 1:
            return Plan("clarify", message="请指定一个物料编码或 ID，以及一个仓库 ID 或全部可见仓库。")
        if not _WAREHOUSE.search(text) and _WAREHOUSE_DETAIL.search(text):
            return Plan("clarify", message="查询指定仓库时请提供仓库 ID。提供后可核对该仓的账面、锁定与可用量。")
        value = (item[1] or item[2]) if item else None
        inherited_warehouse = None
        if not value and re.search(r"(?:这|该|那)(?:个|种|件)?物料|它的库存", text):
            previous_item = memory.get("item") or {}
            value = previous_item.get("id")
            if not re.search(r"全部|所有|各个|跨仓|合计|总库存", text):
                inherited_warehouse = previous_item.get("warehouseId")
        warehouse = _WAREHOUSE.search(text)
        if value:
            args = {"item_id": int(value)} if str(value).isdigit() else {"item_code": value}
            if warehouse:
                args["warehouse_id"] = int(warehouse[1])
            elif inherited_warehouse:
                args["warehouse_id"] = inherited_warehouse
            return Plan("erp", (("query_stock", args),), item_scope=True)
        if warehouse:
            return Plan("clarify", message="请同时提供物料编码或 ID，以便核对该仓库的库存。")
        if not re.search(r"^\s*(?:查询|查一下|查查)?库存\s*[?？。]*$", text):
            return Plan("erp", planner_tools=frozenset({"query_stock"}), item_scope=True)
        return Plan("clarify", message="请提供物料编码或 ID。可同时指定仓库 ID。")

    if re.search(r"超期|逾期|过了.{0,8}到货日", text) and re.search(r"采购|入库|订单", text):
        if _TIME_FILTER.search(text) or re.search(r"(?:超期|逾期).{0,5}(?:天|周)|部分入库|全部入库|已关闭|草稿", text):
            return Plan("clarify", message="当前只支持核对截至今天、期望到货日已过的已审核待入库采购单。")
        supplier = _SUPPLIER.search(text)
        if re.search(r"(?:某|这|该|那)(?:家)?供应商", text) and not supplier:
            entry = memory.get("supplier") or {}
            if not entry.get("id"):
                return Plan("clarify", message="请提供要查询的供应商 ID。")
            args = {"supplier_id": entry["id"]}
        else:
            if ("供应商" in text or _SUPPLIER_CODE.search(text)) and not supplier:
                return Plan("clarify", message="按供应商查询超期订单时，请提供供应商 ID。")
            args = {"supplier_id": int(supplier[1])} if supplier else {}
        if not args and re.search(r"多少|几张|几单|单数", text):
            return Plan("erp", (("get_kpi", {"metric": "overdue_orders"}),))
        return Plan("erp", (("query_purchase_orders", {"overdue_only": True, **args}),))

    if "采购" in text and re.search(r"金额|总额|采购额|花了多少", text):
        if re.search(r"原币|已入库|部分入库|全部入库|已关闭|草稿|各状态|全部状态|全部采购(?:订单|单)|供应商|(?:审核|入库|交货)日期", text):
            return Plan("clarify", message="当前采购金额指标按下单日期汇总已审核待入库订单的人民币金额。若要核对某张订单，请提供完整单号。")
        period = _period(text, today)
        if period is None:
            return Plan("clarify", message="请指定一个下单月份，例如 2026 年 10 月。可用本月、上月或全部期间查询。")
        return Plan("erp", (("get_kpi", {"metric": "purchase_amount", "period": period}),))

    supplier = _SUPPLIER.search(text)
    code = _SUPPLIER_CODE.search(text)
    supplier_followup = re.search(r"(?:这|那|该)家?供应商|它的(?:账期|结算币种)", text)
    if supplier or code or supplier_followup:
        supplier_id = int(supplier[1]) if supplier else None
        if supplier_followup and not supplier_id and not code:
            supplier_id = (memory.get("supplier") or {}).get("id")
        args = ({"supplier_id": supplier_id} if supplier_id else
                {"keyword": code[0]} if code else {})
        if not args:
            return Plan("clarify", message="请给出要核对的供应商 ID 或编码。")
        if re.search(r"订单列表|哪些订单|采购单列表|历史订单明细", text):
            if not supplier_id:
                return Plan("clarify", message="按供应商查看订单列表时，请提供供应商 ID。")
            filters = _order_list_args(text)
            if filters is None:
                return Plan("clarify", message="请指定一个采购单状态或完整单号。")
            return Plan("erp", (("query_purchase_orders", {**args, **filters}),))
        return Plan("erp", (("get_supplier_profile", args),), supplier_scope=True)

    if re.search(r"采购单|采购订单", text):
        list_intent = re.search(r"列表|有哪些|清单|哪[些几]|几张|多少张|单数|最近.{0,6}采购(?:订单|单)", text)
        if list_intent:
            filters = _order_list_args(text)
            if filters is not None and "供应商" not in text:
                return Plan("erp", (("query_purchase_orders", filters),))
        if re.search(r"明细|到货|原币|金额|状态|汇率", text) and not re.search(r"列表|有哪些|清单", text):
            return Plan("clarify", message="请给出完整采购单号，以便核对该单。")
        return Plan("clarify", message="请给出完整采购单号、供应商 ID 或要查询的单据状态。")
    if "供应商" in text and re.search(r"档案|账期|结算|币种|查询|查一下", text):
        return Plan("erp", planner_tools=frozenset({"get_supplier_profile"}), supplier_scope=True)

    # 无法识别为 ERP 事实查询时，从本地知识库寻找依据。没有可核验的条款就说明缺口。
    return Plan("documents", document_calls(text))
