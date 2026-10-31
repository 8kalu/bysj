# -*- coding: utf-8 -*-
"""爬 Vite dev 的模块依赖图，估算浏览器首屏要发多少请求、串行要多久。"""
from __future__ import annotations

import re
import time
import urllib.parse
import urllib.request
from collections import deque

BASE = "http://127.0.0.1"
ENTRY = "/src/views/erp/workbench/index.vue"
MAX_MODULES = 900

IMPORT_RE = re.compile(r"""(?:from|import)\s*\(?\s*["']([^"']+)["']""")
STATIC_RE = re.compile(r"""from\s*["']([^"']+)["']""")
DYNAMIC_RE = re.compile(r"""import\s*\(\s*["']([^"']+)["']""")


def fetch(path: str) -> tuple[str, float]:
    url = BASE + path
    began = time.perf_counter()
    with urllib.request.urlopen(url, timeout=30) as r:
        text = r.read().decode("utf-8", "ignore")
    return text, (time.perf_counter() - began) * 1000


def normalize(spec: str, importer: str) -> str | None:
    if spec.startswith("http") or spec.startswith("data:"):
        return None
    if spec.startswith("/"):
        return spec
    if spec.startswith("."):
        return urllib.parse.urljoin(importer, spec)
    # 裸模块名（理论上前端不会出现，Vite 会重写成 /node_modules/...）
    return None


def main() -> None:
    for label, follow_dynamic in (("静态导入（首屏真正会拉）", False), ("含动态导入（全部路由）", True)):
        print(f"\n===== {label} =====")
        seen: set[str] = set()
        queue = deque([ENTRY])
        total_ms = 0.0
        total_bytes = 0
        failed: list[str] = []
        top: list[tuple[float, str]] = []

        while queue and len(seen) < MAX_MODULES:
            path = queue.popleft()
            clean = path.split("?")[0]
            if clean in seen:
                continue
            seen.add(clean)
            try:
                text, ms = fetch(path)
            except Exception as exc:  # noqa: BLE001
                failed.append(f"{clean} ({exc})")
                continue
            total_ms += ms
            total_bytes += len(text.encode("utf-8"))
            top.append((ms, clean))
            specs = list(STATIC_RE.findall(text))
            if follow_dynamic:
                specs += DYNAMIC_RE.findall(text)
            for spec in specs:
                target = normalize(spec, clean)
                if target and target.split("?")[0] not in seen:
                    queue.append(target)

        top.sort(reverse=True)
        print(f"模块请求数: {len(seen)}")
        print(f"串行总耗时: {total_ms/1000:.2f} s")
        print(f"传输总量:   {total_bytes/1024/1024:.2f} MB")
        print(f"失败:       {len(failed)}")
        print("最慢的 6 个:")
        for ms, p in top[:6]:
            print(f"  {ms:7.1f} ms  {p}")


if __name__ == "__main__":
    main()

