# -*- coding: utf-8 -*-
"""配置代码生成参数并下载生成结果 zip。"""
from __future__ import annotations

import json
import pathlib
import urllib.parse
import urllib.request

BASE = "http://127.0.0.1:8080"
CLIENT_ID = "e5cd7e4891bf95d1d19206ce24a7b32e"
OUT = pathlib.Path(r"C:\Users\zhanghan\Documents\deepseek-harness\default-workspace\erp-ai\.cache")
PARENT_MENU_ID = 1900000000000000001

# 表名 -> 覆盖配置（className 冲突时改名）
OVERRIDES = {
    "md_item":       {"functionName": "物料主数据"},
    "md_supplier":   {"functionName": "供应商主数据"},
    "md_warehouse":  {"functionName": "仓库主数据"},
    "inv_stock":     {
        "functionName": "库存余额",
        "className": "StockBalance",
        "businessName": "stockBalance",
    },
}

TOKEN = ""


def login() -> str:
    body = json.dumps({
        "clientId": CLIENT_ID, "grantType": "password",
        "username": "admin", "password": "admin123",
    }).encode()
    req = urllib.request.Request(BASE + "/auth/login", data=body, method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("clientid", CLIENT_ID)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode())["data"]["access_token"]


def call(method: str, path: str, body: dict | None = None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        BASE + path, data=data, method=method,
        headers={"Authorization": "Bearer " + TOKEN, "clientid": CLIENT_ID,
                 "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())


def main() -> None:
    global TOKEN
    TOKEN = login()
    print("登录成功")

    resp = call("GET", "/tool/gen/list?pageNum=1&pageSize=50")
    tables = {r["tableName"]: r for r in resp["data"]["rows"]}
    print("已导入表:", ", ".join(tables))

    ids = []
    for name, row in tables.items():
        table_id = row["tableId"]
        detail = call("GET", f"/tool/gen/{table_id}")["data"]
        info = detail["info"]
        info["columns"] = detail.get("rows", [])

        info["packageName"] = "org.dromara.erp"
        info["moduleName"] = "erp"
        info["dataName"] = "master"
        info["frontendType"] = "vue"
        info["functionAuthor"] = "zhanghan"
        info["parentMenuId"] = PARENT_MENU_ID
        info["tplCategory"] = "crud"
        info["enableExport"] = True
        info.update(OVERRIDES.get(name, {}))

        r = call("PUT", "/tool/gen", info)
        status = "OK" if r.get("code") == 200 else "FAIL"
        print(f"[{status}] 配置 {name:<14} class={info['className']:<14} "
              f"biz={info['businessName']:<14} url=/erp/{info['businessName']}")
        ids.append(str(table_id))

    OUT.mkdir(parents=True, exist_ok=True)
    zip_path = OUT / "gen-code.zip"
    url = BASE + "/tool/gen/batchGenCode?tableIdStr=" + ",".join(ids)
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + TOKEN,
                                               "clientid": CLIENT_ID})
    with urllib.request.urlopen(req, timeout=120) as r:
        zip_path.write_bytes(r.read())
    print(f"\n下载完成: {zip_path}  ({zip_path.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
