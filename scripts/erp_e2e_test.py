# -*- coding: utf-8 -*-
"""ERP 业务链路端到端测试：登录 → 建单 → 审核 → 入库 → 过账 → 对账。"""
from __future__ import annotations

import json
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8080"
CLIENT_ID = "e5cd7e4891bf95d1d19206ce24a7b32e"
TOKEN = None


def call(method: str, path: str, body: dict | None = None, auth: bool = True):
    url = BASE + path
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    req.add_header("clientid", CLIENT_ID)
    if auth and TOKEN:
        req.add_header("Authorization", "Bearer " + TOKEN)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return {"http": e.code, "body": e.read().decode()[:400]}
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)}


def step(title: str, resp):
    ok = isinstance(resp, dict) and resp.get("code") == 200
    print(f"[{'OK ' if ok else 'FAIL'}] {title}")
    if not ok:
        print("       ", json.dumps(resp, ensure_ascii=False)[:400])
    return resp


def main() -> None:
    global TOKEN

    # 1. 登录
    resp = call("POST", "/auth/login", {
        "clientId": CLIENT_ID,
        "grantType": "password",
        "username": "admin",
        "password": "admin123",
    }, auth=False)
    step("登录", resp)
    if resp.get("code") != 200:
        return
    TOKEN = resp["data"]["access_token"]
    print("        token 前 20 位:", TOKEN[:20])

    # 2. 订单列表
    step("查询采购订单", call("GET", "/erp/po/list?pageNum=1&pageSize=5&status=1"))

    # 记录测试前库存（必须限定仓库，否则会读到别的仓的行）
    resp = call("GET", "/erp/stock/list?pageNum=1&pageSize=1&itemId=1000001&warehouseId=2000001")
    qty_before = float(resp["data"]["rows"][0]["qty"]) if resp.get("code") == 200 and resp["data"]["rows"] else 0.0
    print("        测试前库存 =", qty_before)

    # 3. 建单
    resp = step("创建采购订单", call("POST", "/erp/po", {
        "supplierId": 3000001,
        "orderDate": "2026-10-18",
        "expectDate": "2026-10-30",
        "currency": "CNY",
        "exchangeRate": 1,
        "remark": "端到端测试单",
        "items": [
            {"itemId": 1000001, "qty": 100, "price": 5.5, "expectDate": "2026-10-28"},
        ],
    }))
    if resp.get("code") != 200:
        return
    order_id = resp["data"]
    print("        orderId =", order_id)

    # 4. 明细
    resp = step("查询订单明细", call("GET", f"/erp/po/{order_id}/items"))
    if resp.get("code") != 200 or not resp["data"]:
        return
    order_item_id = resp["data"][0]["id"]

    # 5. 审核
    step("审核订单", call("POST", f"/erp/po/audit/{order_id}"))

    # 6. 重复审核应失败（状态机校验）
    resp = call("POST", f"/erp/po/audit/{order_id}")
    print(f"[{'OK ' if resp.get('code') != 200 else 'FAIL'}] 重复审核被拒绝: {resp.get('msg')}")

    # 7. 建入库单
    resp = step("创建入库单", call("POST", "/erp/receipt", {
        "orderId": order_id,
        "warehouseId": 2000001,
        "receiptDate": "2026-10-20",
        "remark": "端到端测试入库",
        "items": [{"orderItemId": order_item_id, "realQty": 100}],
    }))
    if resp.get("code") != 200:
        return
    receipt_id = resp["data"]

    # 8. 过账
    step("入库过账", call("POST", f"/erp/receipt/post/{receipt_id}"))

    # 9. 重复过账应失败
    resp = call("POST", f"/erp/receipt/post/{receipt_id}")
    print(f"[{'OK ' if resp.get('code') != 200 else 'FAIL'}] 重复过账被拒绝: {resp.get('msg')}")

    # 10. 订单应变为全部入库
    resp = call("GET", f"/erp/po/list?pageNum=1&pageSize=5")
    if resp.get("code") == 200:
        for row in resp["data"]["rows"]:
            if row["id"] == order_id:
                print(f"[{'OK ' if row['status'] == '3' else 'FAIL'}] 订单状态 = {row['status']}（期望 3 全部入库）")

    # 11. 库存对账
    resp = step("库存对账", call("GET", "/erp/stock/check"))
    if resp.get("code") == 200:
        print(f"[{'OK ' if resp['data'] == 0 else 'FAIL'}] 账实不符记录数 = {resp['data']}（期望 0）")

    # 12. 查库存（限定仓库）
    resp = step("查询库存", call("GET", "/erp/stock/list?pageNum=1&pageSize=5&itemId=1000001&warehouseId=2000001"))
    if resp.get("code") == 200 and resp["data"]["rows"]:
        q = float(resp["data"]["rows"][0]["qty"])
        expect = qty_before + 100
        print(f"[{'OK ' if abs(q - expect) < 0.001 else 'FAIL'}] 物料 1000001 库存 = {q}（期望 {expect} = {qty_before} + 100）")

    # 13. 超收应被拒绝
    resp = call("POST", "/erp/receipt", {
        "orderId": order_id,
        "warehouseId": 2000001,
        "receiptDate": "2026-10-21",
        "items": [{"orderItemId": order_item_id, "realQty": 1}],
    })
    print(f"[{'OK ' if resp.get('code') != 200 else 'FAIL'}] 超收被拒绝: {resp.get('msg')}")


if __name__ == "__main__":
    main()
