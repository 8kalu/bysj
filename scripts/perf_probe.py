# -*- coding: utf-8 -*-
"""测量进入系统各环节耗时，定位慢在哪。"""
from __future__ import annotations

import json
import time
import urllib.request

ERP = "http://127.0.0.1:8080"
FE = "http://127.0.0.1"
ASSISTANT = "http://127.0.0.1:8000"
CID = "e5cd7e4891bf95d1d19206ce24a7b32e"


def timed(label: str, url: str, data: bytes | None = None, headers: dict | None = None):
    req = urllib.request.Request(url, data=data, headers=headers or {})
    began = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            body = r.read()
            ms = (time.perf_counter() - began) * 1000
            print(f"{label:<34} {ms:8.1f} ms   {len(body)/1024:7.1f} KB   HTTP {r.status}")
            return body
    except Exception as e:  # noqa: BLE001
        ms = (time.perf_counter() - began) * 1000
        print(f"{label:<34} {ms:8.1f} ms   FAIL  {e}")
        return b""


def main() -> None:
    print("=== 前端静态资源（Vite dev）===")
    timed("GET /", f"{FE}/")
    timed("GET /src/main.ts", f"{FE}/src/main.ts")
    timed("GET /src/views/erp/workbench/index.vue", f"{FE}/src/views/erp/workbench/index.vue")
    timed("GET /src/views/erp/po/index.vue", f"{FE}/src/views/erp/po/index.vue")

    print("\n=== 后端接口 ===")
    timed("GET / (根路径)", f"{ERP}/")
    body = timed("POST /auth/login", f"{ERP}/auth/login",
                 json.dumps({"clientId": CID, "grantType": "password",
                             "username": "admin", "password": "admin123"}).encode(),
                 {"Content-Type": "application/json", "clientid": CID})
    token = ""
    try:
        token = json.loads(body)["data"]["access_token"]
    except Exception:  # noqa: BLE001
        print("登录失败，后续跳过")
        return
    auth = {"Authorization": f"Bearer {token}", "clientid": CID}

    timed("GET /system/user/getInfo", f"{ERP}/system/user/getInfo", headers=auth)
    timed("GET /system/menu/getRouters", f"{ERP}/system/menu/getRouters", headers=auth)
    timed("GET /system/dict/data/type/sys_normal_disable",
          f"{ERP}/system/dict/data/type/sys_normal_disable", headers=auth)
    timed("GET /erp/po/list", f"{ERP}/erp/po/list?pageNum=1&pageSize=8", headers=auth)
    timed("GET /erp/customer/list", f"{ERP}/erp/customer/list?pageNum=1&pageSize=10", headers=auth)

    print("\n=== 助理服务 ===")
    timed("GET /health", f"{ASSISTANT}/health")


if __name__ == "__main__":
    main()
