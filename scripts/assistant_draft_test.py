# -*- coding: utf-8 -*-
"""验证「草稿 → 确认 → 落库 → 可查询」完整闭环。"""
from __future__ import annotations

import json
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8000"
ERP = "http://127.0.0.1:8080"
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
    token = login["data"]["access_token"]

    # 1. 生成草稿（走服务端，草稿存在服务进程内存里）
    s, r = call(f"{BASE}/debug/tool/create_po_draft", {
        "token": token,
        "args": {
            "supplier_id": 3000002,
            "items": [{"item_id": 1000003, "qty": 20, "price": 3.5}],
            "expect_date": "2026-11-10",
            # M2-06：3000002 是 USD 供应商，外币草稿必须显式给汇率
            "exchange_rate": 7.12,
        },
    })
    draft = r.get("result") if isinstance(r, dict) else None
    ok = s == 200 and draft and draft.get("token")
    print(f"[{'OK ' if ok else 'FAIL'}] 生成草稿 token={draft['token'][:8] if ok else r}")
    if not ok:
        return

    # 2. 草稿阶段不应落库
    _, before = call(f"{ERP}/erp/po/list?pageNum=1&pageSize=1",
                     None, {"Authorization": f"Bearer {token}", "clientid": CLIENT_ID})
    before_total = before["data"]["total"]
    print(f"       落库前订单总数 = {before_total}")

    # 3. 确认落库
    s, confirm = call(f"{BASE}/draft/confirm", {"token": token, "draftToken": draft["token"]})
    ok2 = s == 200 and confirm.get("orderId")
    print(f"[{'OK ' if ok2 else 'FAIL'}] 确认落库 → orderId={confirm.get('orderId') if ok2 else confirm}")
    if not ok2:
        return

    # 4. 重复确认应失败（令牌一次性）
    s, again = call(f"{BASE}/draft/confirm", {"token": token, "draftToken": draft["token"]})
    ok3 = s != 200
    print(f"[{'OK ' if ok3 else 'FAIL'}] 重复确认被拒绝: {again.get('detail') if isinstance(again, dict) else again}")

    # 5. 落库后能查到
    _, after = call(f"{ERP}/erp/po/list?pageNum=1&pageSize=5",
                    None, {"Authorization": f"Bearer {token}", "clientid": CLIENT_ID})
    after_total = after["data"]["total"]
    ok4 = after_total == before_total + 1
    print(f"[{'OK ' if ok4 else 'FAIL'}] 落库后订单总数 = {after_total}（应比之前多 1）")

    created = [r for r in after["data"]["rows"] if str(r.get("remark") or "").startswith("由智能助理生成")]
    if created:
        o = created[0]
        print(f"       新订单：{o['orderNo']} 状态={o['status']}（0=草稿）金额={o['totalAmount']}")
    print("\n结论:", "草稿→确认→落库闭环正常" if all([ok, ok2, ok3, ok4]) else "存在问题")


if __name__ == "__main__":
    main()
