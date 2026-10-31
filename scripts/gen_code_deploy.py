# -*- coding: utf-8 -*-
"""把生成结果落到后端模块与前端工程，并生成菜单 SQL。"""
from __future__ import annotations

import pathlib
import re
import shutil

ROOT = pathlib.Path(r"C:\Users\zhanghan\Documents\deepseek-harness\default-workspace\erp-ai")
GEN = ROOT / ".cache" / "gen-out"
BACKEND = ROOT / "vendor" / "RuoYi-Vue-Plus" / "ruoyi-modules" / "ruoyi-erp"
FRONTEND = ROOT / "vendor" / "plus-ui"
BACKUP = ROOT / ".cache" / "erp-src-backup"
ERP_PARENT_MENU = "1900000000000000001"
OLD_PARENT_MENU = "1761400000000000003"


def copy_tree(src: pathlib.Path, dst: pathlib.Path) -> int:
    count = 0
    for f in src.rglob("*"):
        if not f.is_file():
            continue
        rel = f.relative_to(src)
        target = dst / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, target)
        count += 1
    return count


def main() -> None:
    # 1. 备份现有模块源码
    src_java = BACKEND / "src" / "main" / "java" / "org" / "dromara" / "erp"
    if src_java.exists():
        if BACKUP.exists():
            shutil.rmtree(BACKUP)
        shutil.copytree(src_java, BACKUP)
        print(f"已备份到 {BACKUP}")

    # 2. 后端 java
    n1 = copy_tree(GEN / "main" / "java", BACKEND / "src" / "main" / "java")
    # 3. 后端 mapper xml
    n2 = copy_tree(GEN / "main" / "resources" / "mapper" / "erp",
                   BACKEND / "src" / "main" / "resources" / "mapper" / "erp")
    # 4. 前端 api / views
    n3 = copy_tree(GEN / "vue" / "api" / "erp", FRONTEND / "src" / "api" / "erp")
    n4 = copy_tree(GEN / "vue" / "views" / "erp", FRONTEND / "src" / "views" / "erp")
    print(f"后端 java {n1} 个、mapper xml {n2} 个、前端 api {n3} 个、页面 {n4} 个")

    # 5. 合并菜单 SQL，父菜单指向 ERP 目录
    parts = ["USE `ry-erp`;", ""]
    for sql in sorted(GEN.glob("*Menu.sql")):
        text = sql.read_text(encoding="utf-8")
        text = text.replace(OLD_PARENT_MENU, ERP_PARENT_MENU)
        parts.append(f"-- {sql.name}")
        parts.append(text)
        parts.append("")
    out = ROOT / "data" / "sql" / "erp_gen_menu.sql"
    out.write_text("\n".join(parts), encoding="utf-8")
    print(f"菜单 SQL: {out}")


if __name__ == "__main__":
    main()
