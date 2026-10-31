# -*- coding: utf-8 -*-
"""模拟浏览器加载 index.html：把引用的每个资源都拉一遍，检查状态、类型、内容是否被 SPA 回退污染。"""
from __future__ import annotations

import gzip
import re
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8081"


def fetch(path: str):
    req = urllib.request.Request(BASE + path, headers={"Accept-Encoding": "gzip"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            raw = r.read()
            if r.headers.get("Content-Encoding") == "gzip":
                raw = gzip.decompress(raw)
            return r.status, r.headers.get("Content-Type"), raw
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Content-Type"), e.read()


def main() -> None:
    status, ctype, body = fetch("/")
    print(f"index.html: HTTP {status}  {ctype}  {len(body)/1024:.1f} KB")
    html = body.decode("utf-8", "ignore")

    refs = sorted(set(re.findall(r'(?:src|href)="(/[^"]+)"', html)))
    print(f"引用资源 {len(refs)} 个\n")

    problems = []
    for ref in refs:
        if ref.startswith("/prod-api"):
            continue
        st, ct, data = fetch(ref)
        head = data[:24]
        is_html = head.lstrip().startswith(b"<!doctype") or head.lstrip().startswith(b"<html")
        bad_type = ref.endswith(".js") and "javascript" not in (ct or "")
        bad_html = ref.endswith((".js", ".css")) and is_html
        flag = "OK " if st == 200 and not bad_type and not bad_html else "BAD"
        if flag == "BAD":
            problems.append(ref)
        print(f"[{flag}] {st} {(ct or '-'):<32} {len(data)/1024:8.1f} KB  {ref}")

    print()
    if problems:
        print("有问题的资源：")
        for p in problems:
            print("  -", p)
        print("\n典型原因：文件不存在 → 服务器 SPA 回退返回了 index.html，浏览器当 JS 解析失败 → 白屏")
    else:
        print("所有资源正常")


if __name__ == "__main__":
    main()
