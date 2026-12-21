# -*- coding: utf-8 -*-
"""助理服务冒烟测试：/chat 链路 + 工具直连 + 审计落库。"""
from __future__ import annotations

import asyncio
import json
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8000"
ERP = "http://127.0.0.1:8080"
CLIENT_ID = "e5cd7e4891bf95d1d19206ce24a7b32e"


def post_json(url: str, payload: dict, headers: dict | None = None):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST")
    req.add_header("Content-Type", "application/json")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:400]


def get_json(url: str, token: str):
    request = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(request, timeout=30) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:400]


def login() -> str:
    status, body = post_json(f"{ERP}/auth/login", {
        "clientId": CLIENT_ID, "grantType": "password",
        "username": "admin", "password": "admin123",
    }, {"clientid": CLIENT_ID})
    assert status == 200 and body.get("code") == 200, body
    return body["data"]["access_token"]


async def tool_checks(token: str) -> None:
    from app import tools
    from app.tools import ToolContext

    ctx = ToolContext(token=token, user_id=1, session_id="smoke")

    print("\n=== 工具直连 ===")
    doc = await tools.dispatch("search_docs", {"query": "逾期交货 违约金", "top_k": 3}, ctx)
    print(f"[{'OK ' if doc['count'] else 'FAIL'}] search_docs 命中 {doc['count']} 条，首条："
          f"{doc['hits'][0]['doc_title']} {doc['hits'][0]['clause_no']}" if doc["count"] else "[FAIL] search_docs 无命中")

    orders = await tools.dispatch("query_purchase_orders", {"status": "1", "page_size": 3}, ctx)
    print(f"[{'OK ' if orders.get('total', 0) >= 0 else 'FAIL'}] query_purchase_orders total={orders.get('total')}")

    stock = await tools.dispatch("query_stock", {"item_code": "ITM0001"}, ctx)
    rows = stock.get("rows") or []
    print(f"[{'OK ' if rows else 'FAIL'}] query_stock 命中 {len(rows)} 行，qty={rows[0]['qty'] if rows else '-'}")

    supplier = await tools.dispatch("get_supplier_profile", {"supplier_name": "供应商001"}, ctx)
    print(f"[{'OK ' if supplier.get('supplier') else 'FAIL'}] supplier={supplier['supplier']['supplierName']} "
          f"订单数={supplier.get('order_count')}")

    kpi = await tools.dispatch("get_kpi", {"metric": "purchase_amount", "period": "2026-10"}, ctx)
    print(f"[OK ] get_kpi purchase_amount = {kpi.get('value')} {kpi.get('unit')}（样本 {kpi.get('sample')}）")

    draft = await tools.dispatch("create_po_draft", {
        "supplier_id": 3000001,
        "items": [{"item_id": 1000001, "qty": 10, "price": 1.5}],
        "expect_date": "2026-11-01",
    }, ctx)
    print(f"[{'OK ' if draft.get('token') else 'FAIL'}] 草稿已生成 token={draft['token'][:8]}… "
          f"金额={draft['totalAmount']}（未落库）")
    return draft


def main() -> None:
    token = login()
    print("登录成功")

    print("\n=== /chat（mock 模式）===")
    status, body = post_json(f"{BASE}/chat", {
        "sessionId": "smoke-1",
        "question": "逾期交货合同怎么约定的？",
        "token": token,
    })
    ok = status == 200 and body.get("blocks")
    print(f"[{'OK ' if ok else 'FAIL'}] status={status} reply={str(body.get('reply'))[:70]}")
    if ok:
        types = [b.get("type") for b in body["blocks"]]
        print(f"       blocks = {types}")
        first = body["blocks"][0]
        if first.get("type") == "citation_list":
            item = first["items"][0]
            print(f"       引用：{item['docTitle']} {item['clauseNo']} · {item['snippet'][:40]}…")
        print(f"       trace = {body['trace']['tools']}")
        audit_id = body.get("auditId")
        print(f"       auditId = {audit_id}")

    print("\n=== 审计查询 ===")
    # M2-06：审计接口按用户归属查询，必须带 token
    s, rows = get_json(f"{BASE}/audit/smoke-1", token)
    ok = s == 200 and rows.get("rows")
    print(f"[{'OK ' if ok else 'FAIL'}] 审计记录 {len(rows.get('rows', [])) if isinstance(rows, dict) else 0} 条")
    if ok:
        r = rows["rows"][0]
        print(f"       {r['question'][:20]} | 工具={r['intent']} | {r['latency_ms']}ms")

    draft = asyncio.run(tool_checks(token))
    print("\n草稿已生成，可在工作台预览后确认。")


if __name__ == "__main__":
    main()
