# -*- coding: utf-8 -*-
"""验证代码生成器产出的 CRUD 接口。"""
from __future__ import annotations

import json
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8080"
CLIENT_ID = "e5cd7e4891bf95d1d19206ce24a7b32e"
TOKEN = ""


def call(method: str, path: str, body: dict | None = None, auth: bool = True):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json", "clientid": CLIENT_ID}
    if auth and TOKEN:
        headers["Authorization"] = "Bearer " + TOKEN
    req = urllib.request.Request(BASE + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return {"http": e.code, "body": e.read().decode()[:300]}
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)}


def check(title: str, resp, expect_code=200):
    ok = resp.get("code") == expect_code
    print(f"[{'OK ' if ok else 'FAIL'}] {title}")
    if not ok:
        print("       ", json.dumps(resp, ensure_ascii=False)[:300])
    return resp


def main() -> None:
    global TOKEN
    resp = check("登录", call("POST", "/auth/login", {
        "clientId": CLIENT_ID, "grantType": "password",
        "username": "admin", "password": "admin123",
    }, auth=False))
    if resp.get("code") != 200:
        return
    TOKEN = resp["data"]["access_token"]

    for name, path in [
        ("物料列表", "/erp/item/list?pageNum=1&pageSize=3"),
        ("供应商列表", "/erp/supplier/list?pageNum=1&pageSize=3"),
        ("仓库列表", "/erp/warehouse/list?pageNum=1&pageSize=3"),
        ("库存余额列表", "/erp/stockBalance/list?pageNum=1&pageSize=3"),
    ]:
        r = check(name, call("GET", path))
        if r.get("code") == 200:
            print(f"        total = {r['data']['total']}，首条 = "
                  f"{json.dumps(r['data']['rows'][0], ensure_ascii=False)[:140] if r['data']['rows'] else '无'}")

    # 权限校验：未带 token 应被拒绝
    r = call("GET", "/erp/item/list?pageNum=1&pageSize=1", auth=False)
    print(f"[{'OK ' if r.get('code') != 200 else 'FAIL'}] 未登录访问被拒绝: code={r.get('code')}")


if __name__ == "__main__":
    main()
