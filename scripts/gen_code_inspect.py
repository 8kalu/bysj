# -*- coding: utf-8 -*-
"""调用 RuoYi 代码生成器：导入表 → 查看配置。"""
from __future__ import annotations

import json
import urllib.parse
import urllib.request

BASE = "http://127.0.0.1:8080"
CLIENT_ID = "e5cd7e4891bf95d1d19206ce24a7b32e"
TABLES = ["md_item", "md_supplier", "md_warehouse", "inv_stock"]
TOKEN = ""


def login() -> str:
    body = json.dumps({
        "clientId": CLIENT_ID,
        "grantType": "password",
        "username": "admin",
        "password": "admin123",
    }).encode()
    req = urllib.request.Request(BASE + "/auth/login", data=body, method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("clientid", CLIENT_ID)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode())["data"]["access_token"]


def call(method: str, path: str, body: dict | None = None, form: dict | None = None):
    data = None
    headers = {"Authorization": "Bearer " + TOKEN, "clientid": CLIENT_ID}
    if form is not None:
        data = urllib.parse.urlencode(form).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    elif body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(BASE + path, data=data, method=method, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())


def main() -> None:
    global TOKEN
    TOKEN = login()
    print("登录成功")

    # 导入表结构
    resp = call("POST", "/tool/gen/importTable", form={"tables": ",".join(TABLES)})
    print("导入:", resp.get("code"), resp.get("msg"))

    # 列出已导入的表
    resp = call("GET", "/tool/gen/list?pageNum=1&pageSize=50")
    rows = resp["data"]["rows"]
    for row in rows:
        print(f"  tableId={row['tableId']:<22} {row['tableName']:<16} "
              f"class={row['className']:<16} module={row['moduleName']:<10} "
              f"biz={row['businessName']:<12} pkg={row['packageName']}")

    # 看一张表的完整结构
    target = next(r for r in rows if r["tableName"] == "md_item")
    detail = call("GET", f"/tool/gen/{target['tableId']}")
    info = detail["data"]["info"]
    info.pop("columns", None)
    print("\nmd_item 配置样例:")
    print(json.dumps(info, ensure_ascii=False, indent=2)[:1500])


if __name__ == "__main__":
    main()
