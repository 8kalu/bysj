# -*- coding: utf-8 -*-
"""核对 sys_menu 里的 component 路径与前端 src/views 下的实际文件是否一一对应。

RuoYi 用 import.meta.glob('./views/**/*.vue') 建路由表，
菜单里出现一个不存在的 component，路由构建阶段就会抛错，整站白屏。
"""
from __future__ import annotations

import pathlib
import pymysql

VIEWS = pathlib.Path(
    r"C:\Users\zhanghan\Documents\deepseek-harness\default-workspace\erp-ai\vendor\plus-ui\src\views"
)

CONN = dict(host="127.0.0.1", port=3306, user="ruoyi", password="ruoyi123",
            database="ry-erp", charset="utf8mb4",
            cursorclass=pymysql.cursors.DictCursor)


def main() -> None:
    conn = pymysql.connect(**CONN)
    try:
        with conn.cursor() as cur:
            cur.execute("""
                select menu_id, menu_name, path, component, menu_type, status
                from sys_menu
                where menu_type in ('M', 'C')
                order by parent_id, order_num, menu_id
            """)
            menus = cur.fetchall()
    finally:
        conn.close()

    print(f"目录/菜单共 {len(menus)} 条\n")

    missing = []
    checked = 0
    for m in menus:
        comp = (m["component"] or "").strip()
        if not comp or comp in ("Layout", "ParentView", "InnerLink"):
            continue
        checked += 1
        # RuoYi 会把 component 映射成 src/views/<component>.vue
        target = VIEWS / (comp + ".vue")
        if not target.is_file():
            missing.append(m)
            print(f"[缺失] {m['menu_id']}  {m['menu_name']:<12} {m['menu_type']}  {comp}")
        else:
            print(f"[OK ] {m['menu_id']}  {m['menu_name']:<12} {m['menu_type']}  {comp}")

    print(f"\n检查 {checked} 条，缺失 {len(missing)} 条")

    # 检查 path 冲突（同一父级下重复 path 会导致路由 name 重复）
    conn = pymysql.connect(**CONN)
    try:
        with conn.cursor() as cur:
            cur.execute("""
                select parent_id, path, count(*) c, group_concat(menu_name) names
                from sys_menu
                where menu_type in ('M', 'C') and status = '0'
                group by parent_id, path
                having c > 1
            """)
            dups = cur.fetchall()
    finally:
        conn.close()

    print("\n同一父级下 path 重复：", "无" if not dups else "")
    for d in dups:
        print(f"  parent={d['parent_id']} path={d['path']} x{d['c']}  {d['names']}")

    # ERP 子树单独列一遍
    conn = pymysql.connect(**CONN)
    try:
        with conn.cursor() as cur:
            cur.execute("""
                select menu_id, parent_id, menu_name, path, component, menu_type, perms
                from sys_menu
                where menu_id = 1900000000000000001
                   or parent_id = 1900000000000000001
                order by order_num, menu_id
            """)
            erp = cur.fetchall()
    finally:
        conn.close()

    print("\nERP 菜单树：")
    for e in erp:
        print(f"  {e['menu_id']} {e['menu_type']} {e['menu_name']:<14} path={e['path']:<14} comp={e['component'] or '-'}")


if __name__ == "__main__":
    main()
