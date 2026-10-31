# -*- coding: utf-8 -*-
"""从初始化脚本中抽取指定表的 INSERT 语句。"""
from __future__ import annotations

import re
import pathlib

SQL_DIR = pathlib.Path(
    r"C:\Users\zhanghan\Documents\deepseek-harness\default-workspace\erp-ai\vendor\RuoYi-Vue-Plus\script\sql"
)
OUT = pathlib.Path(r"C:\Users\zhanghan\Documents\deepseek-harness\default-workspace\erp-ai\data\sql")

TARGETS = {
    "sys_client", "sys_oss_config", "sys_oss", "sys_message",
    "sys_login_info", "test_demo", "test_tree",
}

INSERT_RE = re.compile(r"insert\s+into\s+`?(\w+)`?\s", re.IGNORECASE)


def main() -> None:
    statements: list[tuple[str, str]] = []
    for fname in ("ry_vue.sql", "ry_ai.sql", "ry_job.sql", "ry_workflow.sql"):
        f = SQL_DIR / fname
        if not f.exists():
            continue
        text = f.read_text(encoding="utf-8", errors="ignore")
        # 按行尾分号切分，避免把多行 VALUES 拆散
        for chunk in re.split(r";\s*\n", text):
            m = INSERT_RE.match(chunk.strip())
            if m and m.group(1).lower() in TARGETS:
                statements.append((m.group(1).lower(), chunk.strip() + ";"))

    counts: dict[str, int] = {}
    for name, _ in statements:
        counts[name] = counts.get(name, 0) + 1

    lines = ["USE `ry-vue`;", "-- 补充缺失的种子数据", ""]
    lines.extend(stmt for _, stmt in statements)
    (OUT / "missing_seed.sql").write_text("\n".join(lines), encoding="utf-8")

    print(f"抽取 INSERT 语句 {len(statements)} 条")
    for k, v in sorted(counts.items()):
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
