# -*- coding: utf-8 -*-
"""数据权限验证：同一列表接口，三个角色看到不同结果。"""
from __future__ import annotations

import json
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8080"
CLIENT_ID = "e5cd7e4891bf95d1d19206ce24a7b32e"

USERS = {
    "admin": "admin123",   # 研发部门(103)  超级管理员 data_scope=1 全部
    "test": "666666",      # 市场部门(108)  data_scope=4 本部门及以下
    "test1": "666666",     # 长沙分公司(102) data_scope=5 仅本人
}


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


def login(name: str) -> str | None:
    r = call("POST", "/auth/login", {
        "clientId": CLIENT_ID, "grantType": "password",
        "username": name, "password": USERS[name],
    })
    if r.get("code") != 200:
        print(f"[FAIL] 登录 {name}: {r.get('msg')}")
        return None
    return r["data"]["access_token"]


def create_order(token: str, remark: str) -> int | None:
    r = call("POST", "/erp/po", {
        "supplierId": 3000001,
        "orderDate": "2026-10-18",
        "expectDate": "2026-10-30",
        "remark": remark,
        "items": [{"itemId": 1000001, "qty": 10, "price": 1.5}],
    }, token)
    if r.get("code") != 200:
        print(f"[FAIL] 建单 {remark}: {r.get('msg')}")
        return None
    return r["data"]


def list_orders(token: str) -> list[dict]:
    r = call("GET", "/erp/po/list?pageNum=1&pageSize=100", None, token)
    if r.get("code") != 200:
        print(f"[FAIL] 列表: {r.get('msg')}")
        return []
    return r["data"]["rows"]


def main() -> None:
    tokens = {name: login(name) for name in USERS}
    for name, tok in tokens.items():
        print(f"[{'OK ' if tok else 'FAIL'}] 登录 {name}")

    created = {}
    for name, tok in tokens.items():
        if not tok:
            continue
        oid = create_order(tok, f"数据权限测试单-{name}")
        if oid:
            created[name] = oid
            print(f"       {name} 建单 → id={oid}")

    print("\n--- 各角色可见订单数 ---")
    visible = {}
    for name, tok in tokens.items():
        if not tok:
            continue
        rows = list_orders(tok)
        ids = {r["id"] for r in rows}
        visible[name] = ids
        hit = {k: (v in ids) for k, v in created.items()}
        print(f"{name:<7} 共 {len(rows):>3} 条   看得到: {hit}")

    print("\n--- 断言 ---")
    ok = True
    if visible.get("admin"):
        missing = [k for k, v in created.items() if v not in visible["admin"]]
        print(f"[{'OK ' if not missing else 'FAIL'}] admin 应看到全部，缺失: {missing}")
        ok &= not missing
    if visible.get("test") is not None:
        only_test = created.get("test") in visible["test"]
        leak = created.get("test1") in visible["test"]
        print(f"[{'OK ' if only_test and not leak else 'FAIL'}] test(本部门及以下) 只应看到自己的单")
        ok &= only_test and not leak
    if visible.get("test1") is not None:
        only_t1 = created.get("test1") in visible["test1"]
        leak = created.get("test") in visible["test1"]
        print(f"[{'OK ' if only_t1 and not leak else 'FAIL'}] test1(仅本人) 只应看到自己的单")
        ok &= only_t1 and not leak

    # 越权访问详情
    if tokens.get("test") and created.get("test1"):
        r = call("GET", f"/erp/po/{created['test1']}/items", None, tokens["test"])
        denied = r.get("code") != 200
        print(f"[{'OK ' if denied else 'FAIL'}] test 访问 test1 的订单详情被拒绝: {r.get('msg')}")
        ok &= denied

    print("\n结论:", "全部通过" if ok else "存在未通过项")


if __name__ == "__main__":
    main()
