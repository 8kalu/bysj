# -*- coding: utf-8 -*-
"""对比 RuoYi 初始化脚本与现有库，生成缺失表的 DDL。"""
from __future__ import annotations

import re
import pathlib
import sys

SQL_DIR = pathlib.Path(
    r"C:\Users\zhanghan\Documents\deepseek-harness\default-workspace\erp-ai\vendor\RuoYi-Vue-Plus\script\sql"
)
OUT = pathlib.Path(r"C:\Users\zhanghan\Documents\deepseek-harness\default-workspace\erp-ai\data\sql")

CREATE_RE = re.compile(r"create\s+table\s+(?:if\s+not\s+exists\s+)?`?(\w+)`?", re.IGNORECASE)


def parse_file(path: pathlib.Path) -> list[tuple[str, str]]:
    text = path.read_text(encoding="utf-8", errors="ignore")
    results = []
    for m in CREATE_RE.finditer(text):
        name = m.group(1)
        start = m.start()
        # 语句到第一个分号结束（create table 内部无分号）
        end = text.find(";", m.end())
        if end == -1:
            continue
        stmt = text[start:end + 1]
        results.append((name, stmt))
    return results


def main() -> None:
    existing_file = pathlib.Path(sys.argv[1])
    existing = {
        line.strip().lower()
        for line in existing_file.read_text(encoding="utf-8").splitlines()
        if line.strip()
    }

    all_tables: dict[str, tuple[str, str]] = {}
    for fname in ("ry_vue.sql", "ry_ai.sql", "ry_job.sql", "ry_workflow.sql"):
        f = SQL_DIR / fname
        if not f.exists():
            continue
        for name, stmt in parse_file(f):
            all_tables.setdefault(name.lower(), (name, stmt))

    missing = [(n, s) for key, (n, s) in all_tables.items() if key not in existing]

    header = [
        "USE `ry-vue`;",
        "-- 由 gen_missing_ddl.py 自动生成：补建 6.0.0 新增而旧库缺失的表",
        "",
    ]
    body = [stmt + "\n" for _, stmt in missing]
    (OUT / "missing_ddl.sql").write_text("\n".join(header) + "\n".join(body), encoding="utf-8")

    print(f"脚本中定义的表: {len(all_tables)}")
    print(f"库中已有:      {len(existing)}")
    print(f"缺失:          {len(missing)}")
    for name, _ in missing:
        print("  -", name)


if __name__ == "__main__":
    main()
