# -*- coding: utf-8 -*-
"""验证「草稿 → 确认 → 落库 → 可查询」完整闭环。"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = os.getenv("ERP_ASSISTANT_URL", "http://127.0.0.1:8000")
ERP = os.getenv("ERP_BASE_URL", "http://127.0.0.1:8080")
CLIENT_ID = "e5cd7e4891bf95d1d19206ce24a7b32e"


def call(url: str, payload: dict | None, headers: dict | None = None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method="POST" if payload is not None else "GET")
    req.add_header("Content-Type", "application/json")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        try:
            return e.code, json.loads(body)
        except Exception:  # noqa: BLE001
            return e.code, body[:300]


def main() -> None:
    _, login = call(f"{ERP}/auth/login", {
        "clientId": CLIENT_ID, "grantType": "password",
        "username": "admin", "password": "admin123",
    }, {"clientid": CLIENT_ID})
    assert login.get("code") == 200, "演示账号登录失败"
    token = login["data"]["access_token"]

    headers = {"Authorization": f"Bearer {token}", "clientid": CLIENT_ID}

    def orders():
        _, body = call(f"{ERP}/erp/po/list?pageNum=1&pageSize=20", None, headers)
        assert body.get("code") == 200, "采购订单列表查询失败"
        return body["data"]

    before = orders()["total"]
    status, response = call(f"{BASE}/debug/tool/create_po_draft", {
        "token": token,
        "args": {
            "supplier_id": 3000002,
            "items": [{"item_id": 1000003, "qty": 20, "price": 3.5}],
            "expect_date": "2026-11-10",
            "exchange_rate": 7.12,
        },
    })
    draft = response.get("result")
    assert status == 200 and draft and draft.get("token"), "生成草稿失败"
    assert orders()["total"] == before, "草稿生成时不应写订单"
    print("[OK ] 生成草稿尚未建单")

    confirm_url = f"{BASE}/draft/confirm"
    payload = {"token": token, "draftToken": draft["token"]}
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: call(confirm_url, payload), range(4)))
    assert all(status == 200 and result.get("orderId") for status, result in results), results
    order_id = results[0][1]["orderId"]
    assert all(result["orderId"] == order_id for _, result in results), "确认结果的订单号不一致"
    assert orders()["total"] == before + 1, "并发确认必须且只能新增一张订单"
    print("[OK ] 四次并发确认返回同一订单")

    status, result = call(confirm_url, payload)
    assert status == 200 and result["orderId"] == order_id, "串行重试应返回原订单"
    print("[OK ] 草稿清理后的重试仍返回原订单")

    status, _ = call(confirm_url, {**payload, "exchangeRate": 7.15})
    assert status == 409 and orders()["total"] == before + 1, "已确认订单禁止通过重试更改汇率"
    print("[OK ] 重试时更改汇率被拒绝")

    order = next(row for row in orders()["rows"] if str(row["id"]) == str(order_id))
    assert order["status"] == "0" and float(order["amountBase"]) == 498.4
    print("[OK ] 订单保持草稿状态，本位币金额正确")


if __name__ == "__main__":
    main()
