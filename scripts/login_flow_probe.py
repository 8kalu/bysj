# -*- coding: utf-8 -*-
"""模拟浏览器完整登录链路，对比 dev(80) / dist(8081) / 直连(8080) 三种入口。"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

CID = "e5cd7e4891bf95d1d19206ce24a7b32e"
LOGIN = {"clientId": CID, "grantType": "password", "username": "admin", "password": "admin123"}


def call(base: str, path: str, body=None, token: str | None = None, timeout: float = 60):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json", "clientid": CID}
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(base + path, data=data, headers=headers)
    began = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            return r.status, raw, (time.perf_counter() - began) * 1000
    except urllib.error.HTTPError as e:
        return e.code, e.read(), (time.perf_counter() - began) * 1000
    except Exception as exc:  # noqa: BLE001
        return "ERR", str(exc).encode(), (time.perf_counter() - began) * 1000


def flow(label: str, base: str) -> None:
    print(f"\n===== {label}  ({base}) =====")
    total = 0.0

    status, body, ms = call(base, "/auth/code")
    total += ms
    try:
        captcha_on = json.loads(body).get("captchaEnabled")
    except Exception:  # noqa: BLE001
        captcha_on = "?"
    print(f"{'/auth/code':<28} {ms:7.1f} ms  HTTP {status}  captchaEnabled={captcha_on}")

    status, body, ms = call(base, "/auth/login", LOGIN)
    total += ms
    token = ""
    try:
        token = json.loads(body)["data"]["access_token"]
    except Exception:  # noqa: BLE001
        pass
    print(f"{'/auth/login':<28} {ms:7.1f} ms  HTTP {status}  {'拿到 token' if token else 'FAIL'}")

    for path in ("/system/user/getInfo", "/system/menu/getRouters",
                 "/system/dict/data/type/sys_normal_disable"):
        status, _, ms = call(base, path, token=token)
        total += ms
        print(f"{path:<28} {ms:7.1f} ms  HTTP {status}")

    print(f"{'小计（不含静态资源）':<28} {total:7.1f} ms")


def probe_message_endpoint() -> None:
    print("\n===== 消息推送端点 =====")
    for base, prefix in (("http://127.0.0.1:8080", ""),
                         ("http://127.0.0.1", "/dev-api"),
                         ("http://127.0.0.1:8081", "/prod-api")):
        status, body, ms = call(base, prefix + "/resource/message", timeout=6)
        preview = body[:80].decode("utf-8", "ignore").replace("\n", " ")
        print(f"{base + prefix:<32} {ms:7.1f} ms  HTTP {status}  {preview}")


def main() -> None:
    flow("dev 服务器（浏览器默认，80）", "http://127.0.0.1/dev-api")
    flow("dist 服务器（8081）", "http://127.0.0.1:8081/prod-api")
    flow("直连后端（8080）", "http://127.0.0.1:8080")
    probe_message_endpoint()


if __name__ == "__main__":
    main()
