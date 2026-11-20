# -*- coding: utf-8 -*-
"""验证入库单的数据权限：不同角色只能看到自己的入库单。"""
from __future__ import annotations

import json
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8080"
CLIENT_ID = "e5cd7e4891bf95d1d19206ce24a7b32e"
USERS = {"admin": "admin123", "test": "666666", "test1": "666666"}


def call(method: str, path: str, body=None, token: str | None = None) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json", "clientid": CLIENT_ID}
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(BASE + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode())
        except Exception:  # noqa: BLE001
            return {"code": e.code, "msg": "http error"}


def login(u: str) -> str:
    return call("POST", "/auth/login", {
        "clientId": CLIENT_ID, "grantType": "password", "username": u, "password": USERS[u],
    })["data"]["access_token"]


def main() -> None:
    tokens = {u: login(u) for u in USERS}
    created: dict[str, int] = {}

    for user, tok in tokens.items():
        # 建单 → 审核 → 建入库单
        r = call("POST", "/erp/po", {
            "supplierId": 3000002, "orderDate": "2026-10-18",
            "currency": "CNY", "exchangeRate": 1,
            "remark": f"入库权限测试-{user}",
            "items": [{"itemId": 1000002, "qty": 5, "price": 2}],
        }, tok)
        order_id = r["data"]
        items = call("GET", f"/erp/po/{order_id}/items", token=tok)["data"]
        a = call("POST", f"/erp/po/audit/{order_id}", token=tok)
        rc = call("POST", "/erp/receipt", {
            "orderId": order_id, "warehouseId": 2000001, "receiptDate": "2026-10-20",
            "items": [{"orderItemId": items[0]["id"], "realQty": 5}],
        }, tok)
        print(f"{user:<6} 建单 {r.get('code')} 审核 {a.get('code')} 入库 {rc.get('code')}")
        if rc.get("code") == 200:
            created[user] = rc["data"]

    print("\n--- 各角色可见入库单 ---")
    visible: dict[str, set] = {}
    ok = True
    for user, tok in tokens.items():
        res = call("GET", "/erp/receipt/list?pageNum=1&pageSize=100", token=tok)
        rows = res.get("data", {}).get("rows", []) if res.get("code") == 200 else []
        ids = {r["id"] for r in rows}
        visible[user] = ids
        seen = {k: (v in ids) for k, v in created.items()}
        print(f"{user:<6} 共 {len(rows):>3} 条   看得到: {seen}")

    for user in ("test", "test1"):
        if user not in created:
            continue
        own = created[user] in visible.get(user, set())
        leak = any(created[o] in visible.get(user, set()) for o in created if o != user)
        flag = "OK " if own and not leak else "FAIL"
        print(f"[{flag}] {user} 只看到自己的入库单")
        ok &= own and not leak

    if "admin" in created:
        miss = [u for u, rid in created.items() if rid not in visible.get("admin", set())]
        print(f"[{'OK ' if not miss else 'FAIL'}] admin 能看到全部（缺失 {miss}）")
        ok &= not miss

    print("\n结论:", "入库单数据权限生效" if ok else "存在越权")


if __name__ == "__main__":
    main()
