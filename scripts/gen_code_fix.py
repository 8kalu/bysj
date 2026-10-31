# -*- coding: utf-8 -*-
"""修正列类型（char(1) -> String）后重新生成代码。"""
from __future__ import annotations

import json
import pathlib
import urllib.request

BASE = "http://127.0.0.1:8080"
CLIENT_ID = "e5cd7e4891bf95d1d19206ce24a7b32e"
OUT = pathlib.Path(r"C:\Users\zhanghan\Documents\deepseek-harness\default-workspace\erp-ai\.cache")

# 需要改回 String 的列（char(1) 被识别成 Boolean，与手写业务代码不兼容）
STRING_COLUMNS = {"status", "del_flag"}
# 这些列继承自 BaseEntity，不需要出现在查询条件与列表里
SUPER_COLUMNS = {"create_dept", "create_by", "create_time", "update_by", "update_time"}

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

    rows = call("GET", "/tool/gen/list?pageNum=1&pageSize=50")["data"]["rows"]
    ids = []
    for row in rows:
        tid = row["tableId"]
        detail = call("GET", f"/tool/gen/{tid}")["data"]
        info, columns = detail["info"], detail.get("rows", [])

        for col in columns:
            name = col["columnName"]
            if name in STRING_COLUMNS:
                col["javaType"] = "String"
                col["htmlType"] = "radio"
            if name in SUPER_COLUMNS:
                col["isQuery"] = "0"
                col["isList"] = "0"

        info["columns"] = columns
        info["dataName"] = "master"
        r = call("PUT", "/tool/gen", info)
        print(f"[{'OK' if r.get('code') == 200 else 'FAIL'}] {row['tableName']}  {r.get('msg')}")
        ids.append(str(tid))

    zip_path = OUT / "gen-code.zip"
    url = BASE + "/tool/gen/batchGenCode?tableIdStr=" + ",".join(ids)
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + TOKEN,
                                               "clientid": CLIENT_ID})
    with urllib.request.urlopen(req, timeout=120) as r:
        zip_path.write_bytes(r.read())
    print(f"下载: {zip_path} ({zip_path.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
