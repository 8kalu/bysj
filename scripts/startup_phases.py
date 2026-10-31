# -*- coding: utf-8 -*-
"""从后端启动日志里提取各阶段耗时。

日志格式特殊：时间戳与消息分两行（Spring 控制台 appender），
例如：
    2026-10-18 15:54:09 [main] INFO o.d.DromaraApplication
     - Starting DromaraApplication ...
所以需要成对解析。
"""
from __future__ import annotations

import pathlib
import re
import sys
from datetime import datetime

KEYS = [
    "Starting DromaraApplication",
    "jetty-",
    "初始化 jackson",
    "master - Start completed",
    "初始化 redis 配置",
    "Redisson",
    "【warm-flow】",
    "mybatis plus join SqlInjector",
    "Started oejs.ServerConnector",
    "Started DromaraApplication",
]

TS = re.compile(r"(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})")


def load(path: pathlib.Path) -> str:
    raw = path.read_bytes()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff") or b"\x00" in raw[:8]:
        text = raw.decode("utf-16-le", errors="ignore")
    else:
        text = raw.decode("utf-8", errors="ignore")
    return re.sub(r"\x1b\[[0-9;]*m", "", text)


def main() -> None:
    text = load(pathlib.Path(sys.argv[1]))
    lines = text.splitlines()

    records: list[tuple[str, str]] = []
    pending_ts: str | None = None
    for line in lines:
        m = TS.search(line)
        if m and line.strip().startswith(m.group(1)[:10]):
            pending_ts = m.group(1)
            continue
        if pending_ts and line.lstrip().startswith("-"):
            records.append((pending_ts, line.lstrip()[1:].strip()))
            pending_ts = None

    rows = []
    for ts, body in records:
        for key in KEYS:
            if key in body:
                rows.append((ts, body[:86]))
                break

    began = datetime.strptime(rows[0][0], "%Y-%m-%d %H:%M:%S") if rows else None
    prev = None
    for ts, body in rows:
        moment = datetime.strptime(ts, "%Y-%m-%d %H:%M:%S")
        delta = "" if prev is None else f"+{int((moment - prev).total_seconds())}s"
        prev = moment
        print(f"{ts[11:]} {delta:>5}  {body}")

    if began and rows:
        end = datetime.strptime(rows[-1][0], "%Y-%m-%d %H:%M:%S")
        print(f"\n首条到 Started 的跨度: {int((end - began).total_seconds())} s")


if __name__ == "__main__":
    main()
