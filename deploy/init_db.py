"""初始化新的 ry-erp 库，或有序升级已安装的库。需要 MySQL 8 和 PyMySQL。"""
from __future__ import annotations

import argparse
import os
from pathlib import Path

import pymysql
from pymysql.constants import CLIENT


ROOT = Path(__file__).resolve().parent.parent
BASE_SQL = (
    "vendor/RuoYi-Vue-Plus/script/sql/ry_vue.sql",
    "data/schema/erp_schema.sql",
    "data/schema/so_schema.sql",
    "data/schema/kb_schema.sql",
    "data/sql/erp_transfer_schema.sql",
    "data/sql/erp_menu.sql",
    "data/sql/erp_gen_menu.sql",
    "data/sql/erp_customer_menu.sql",
    "data/sql/erp_perm.sql",
    "data/sql/erp_po_menu.sql",
    "data/sql/erp_sales_menu.sql",
    "data/sql/erp_so_menu.sql",
    "data/sql/erp_statement_menu.sql",
    "data/sql/erp_reverse_menu.sql",
    "data/sql/erp_transfer_menu.sql",
    "data/sql/erp_workbench_menu.sql",
)


def apply_sql(cursor, path: Path) -> None:
    relative_path = path.relative_to(ROOT)
    try:
        cursor.execute(path.read_text(encoding="utf-8-sig"))
        while cursor.nextset():
            pass
    except pymysql.MySQLError as exc:
        raise SystemExit(f"{relative_path} 执行失败：{exc}") from exc
    print(relative_path, flush=True)


def migrate(cursor) -> None:
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS erp_schema_version (
            migration VARCHAR(128) PRIMARY KEY,
            applied_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        ) ENGINE=InnoDB
        """)
    cursor.execute("SELECT migration FROM erp_schema_version")
    applied = {row[0] for row in cursor.fetchall()}
    for path in sorted((ROOT / "data/migrations").glob("*.sql")):
        if path.name not in applied:
            apply_sql(cursor, path)
            cursor.execute("INSERT INTO erp_schema_version (migration) VALUES (%s)", (path.name,))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--upgrade", action="store_true", help="仅应用尚未登记的新迁移")
    mode.add_argument("--demo", action="store_true", help="创建全新库并导入演示样本和启用演示账号")
    args = parser.parse_args()

    with pymysql.connect(
        host=os.getenv("ERP_DB_HOST", "127.0.0.1"),
        port=int(os.getenv("ERP_DB_PORT", "3306")),
        user=os.getenv("ERP_DB_USER", "ruoyi"),
        password=os.getenv("ERP_DB_PASSWORD", ""),
        charset="utf8mb4",
        autocommit=True,
        client_flag=CLIENT.MULTI_STATEMENTS,
    ) as conn, conn.cursor() as cursor:
        cursor.execute("SELECT GET_LOCK('bysj:ry-erp:schema', 10)")
        if cursor.fetchone()[0] != 1:
            raise SystemExit("另一个会话正在安装或升级 ry-erp，请稍后再试")
        if not args.upgrade:
            try:
                cursor.execute("CREATE DATABASE `ry-erp` CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci")
            except pymysql.MySQLError as exc:
                if exc.args[0] == 1007:
                    raise SystemExit("ry-erp 已存在。为已有 ERP 库应用增量迁移请使用 --upgrade") from None
                raise
        cursor.execute("USE `ry-erp`")
        if not args.upgrade:
            for path in BASE_SQL:
                apply_sql(cursor, ROOT / path)
            if args.demo:
                apply_sql(cursor, ROOT / "data/sql/seed_master.sql")
                apply_sql(cursor, ROOT / "data/sql/seed_kb_demo.sql")
            else:
                cursor.execute("UPDATE sys_user SET status = '1' WHERE user_name IN ('test', 'test1')")
        migrate(cursor)
    print("数据库升级完成" if args.upgrade else "数据库初始化完成")


if __name__ == "__main__":
    main()
