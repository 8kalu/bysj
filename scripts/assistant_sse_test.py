# -*- coding: utf-8 -*-
"""验证 /chat/stream 的 SSE 事件序列。"""
from __future__ import annotations

import json
import urllib.request

BASE = "http://127.0.0.1:8000"
ERP = "http://127.0.0.1:8080"
CLIENT_ID = "e5cd7e4891bf95d1d19206ce24a7b32e"


def post(url: str, payload: dict, headers: dict | None = None):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST")
    req.add_header("Content-Type", "application/json")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    return urllib.request.urlopen(req, timeout=60)


def main() -> None:
    login = json.loads(post(f"{ERP}/auth/login", {
        "clientId": CLIENT_ID, "grantType": "password",
        "username": "admin", "password": "admin123",
    }, {"clientid": CLIENT_ID}).read().decode())
    token = login["data"]["access_token"]

    resp = post(f"{BASE}/chat/stream", {
        "sessionId": "sse-1",
        "question": "逾期交货合同怎么约定的？",
        "token": token,
    })
    print("HTTP", resp.status, "| content-type:", resp.headers.get("content-type"))

    events = []
    for raw in resp:
        line = raw.decode("utf-8", "ignore").strip()
        if not line.startswith("data:"):
            continue
        ev = json.loads(line[5:].strip())
        events.append(ev)
        kind = ev.get("type")
        if kind == "step_start":
            print(f"  → step_start  {ev['tool']}  args={ev.get('args')}")
        elif kind == "step_end":
            print(f"  ← step_end    {ev['tool']}  {ev['status']}  {ev['ms']}ms")
        elif kind == "block":
            print(f"  ■ block       {ev['block'].get('type')}  {ev['block'].get('title','')}")
        elif kind == "done":
            print(f"  ✓ done        reply={ev['reply'][:40]}… blocks={len(ev['blocks'])} auditId={ev['auditId']}")
        elif kind == "error":
            print(f"  ✗ error       {ev.get('message')}")

    kinds = [e["type"] for e in events]
    print("\n事件序列:", kinds)
    ok = ("step_start" in kinds and "step_end" in kinds and "block" in kinds
          and kinds[-1] == "done")
    print("结论:", "SSE 链路正常" if ok else "缺少预期事件")


if __name__ == "__main__":
    main()
