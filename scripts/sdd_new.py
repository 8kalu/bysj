# -*- coding: utf-8 -*-
"""从模板创建一份 SDD 需求三件套（spec / plan / tasks）。

用法：
    python scripts/sdd_new.py M2-03 单据红冲
    python scripts/sdd_new.py M2-04 库存调拨 --force
"""
from __future__ import annotations

import argparse
import datetime as dt
import pathlib
import re
import sys

PROJECT = pathlib.Path(__file__).resolve().parent.parent / "erp-ai"
SDD = PROJECT / "docs" / "sdd"
TEMPLATES = SDD / "templates"
SPECS = SDD / "specs"

ID_PATTERN = re.compile(r"^M\d{1,2}-\d{2}$")


def main() -> int:
    parser = argparse.ArgumentParser(description="创建 SDD 需求三件套")
    parser.add_argument("spec_id", help="需求编号，如 M2-03")
    parser.add_argument("short_name", help="短名，如 单据红冲")
    parser.add_argument("--force", action="store_true", help="覆盖已存在的目录")
    args = parser.parse_args()

    spec_id = args.spec_id.strip()
    short_name = args.short_name.strip()

    if not ID_PATTERN.match(spec_id):
        print(f"[错误] 编号格式应为 M<阶段>-<两位序号>，例如 M2-03，收到：{spec_id}", file=sys.stderr)
        return 2
    if not short_name:
        print("[错误] 短名不能为空", file=sys.stderr)
        return 2

    if not TEMPLATES.is_dir():
        print(f"[错误] 模板目录不存在：{TEMPLATES}", file=sys.stderr)
        return 2

    target = SPECS / f"{spec_id}-{short_name}"
    if target.exists() and not args.force:
        print(f"[跳过] 已存在：{target}（加 --force 覆盖）", file=sys.stderr)
        return 1

    target.mkdir(parents=True, exist_ok=True)
    today = dt.date.today().isoformat()

    for name in ("spec", "plan", "tasks"):
        src = TEMPLATES / f"{name}.md"
        text = src.read_text(encoding="utf-8")
        text = text.replace("{编号}", spec_id).replace("{短名}", short_name).replace("{日期}", today)
        (target / f"{name}.md").write_text(text, encoding="utf-8")

    print(f"已创建：{target}")
    for name in ("spec", "plan", "tasks"):
        print(f"  - {name}.md")
    print("\n下一步：填 spec.md 的 §1-§9，然后运行")
    print(f"  python scripts/sdd_check.py {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
