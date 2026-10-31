"""MySQL 访问（只读为主，审计写入另行处理）。"""
from __future__ import annotations

from contextlib import contextmanager

import pymysql

from . import config


def _connect() -> pymysql.connections.Connection:
    return pymysql.connect(
        host=config.DB_HOST,
        port=config.DB_PORT,
        user=config.DB_USER,
        password=config.DB_PASSWORD,
        database=config.DB_NAME,
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True,
        connect_timeout=5,
    )


@contextmanager
def cursor():
    conn = _connect()
    try:
        with conn.cursor() as cur:
            yield cur
    finally:
        conn.close()


def query(sql: str, args=None) -> list[dict]:
    with cursor() as cur:
        cur.execute(sql, args or ())
        return list(cur.fetchall())


def execute(sql: str, args=None) -> int:
    with cursor() as cur:
        return cur.execute(sql, args or ())
