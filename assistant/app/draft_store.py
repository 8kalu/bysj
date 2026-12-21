"""采购订单草稿存储（M3-01）。

之前草稿放在 ``tools._DRAFTS`` 进程内存 dict 里，助理一重启用户手里的确认令牌就失效。
这里统一改为 Redis 临时键：

    键      erp-ai:draft:<token>
    值      JSON 序列化的草稿 dict
    过期    SETEX，秒数取 config.DRAFT_TTL_SECONDS（默认 900）

设计口径：
- **不做内存双写**：两份状态一定会不一致，重启后内存缺失本身就是这个 bug 的根因。
- **fail-closed**：Redis 不可用时抛 DraftStoreError，由上层转成明确报错，
  绝不静默降级回内存（那样会「看起来成功、重启就丢」）。
- 与后端 Sa-Token 共用同一个 Redis 实例，但只用 ``erp-ai:draft:`` 前缀，不碰它的键空间。
"""
from __future__ import annotations

import hashlib
import json

import redis
from redis.backoff import NoBackoff
from redis.retry import Retry

from . import config

# 本机 vendored 依赖 assistant/libs 里是 redis-py 8.1.0（纯 Python，无需 hiredis）
_client: redis.Redis | None = None


class DraftStoreError(RuntimeError):
    """草稿存储不可用；上层必须明确报错，不允许降级。"""


def _conn() -> redis.Redis:
    global _client
    if _client is None:
        _client = redis.Redis(
            host=config.REDIS_HOST,
            port=config.REDIS_PORT,
            password=config.REDIS_PASSWORD or None,
            db=config.REDIS_DB,
            decode_responses=True,
            # 本机 Redis 较老，不支持 `HELLO 3`（实测报 unknown command HELLO）；
            # redis-py 8.x 默认 RESP3 握手，这里强制 RESP2 才能连上
            protocol=2,
            socket_timeout=config.REDIS_TIMEOUT,
            socket_connect_timeout=config.REDIS_TIMEOUT,
            # 不重试：Redis 挂了就该立刻报错，而不是在 /health 里卡好几秒
            retry=Retry(NoBackoff(), 0),
            retry_on_error=[],
        )
    return _client


def request_id(token: str) -> str:
    """ERP 幂等请求号。确认令牌只留在草稿与用户会话中。"""
    return hashlib.sha256(f"erp:po:draft:{token}".encode()).hexdigest()


def key(token: str) -> str:
    return f"{config.DRAFT_KEY_PREFIX}{token}"


def ping() -> bool:
    """/health 用：连不上返回 False，不抛异常。"""
    try:
        return bool(_conn().ping())
    except Exception:  # noqa: BLE001
        return False


def save(token: str, draft: dict, ttl: int | None = None) -> None:
    """写入草稿并设 TTL；Redis 异常一律转 DraftStoreError。"""
    seconds = ttl or config.DRAFT_TTL_SECONDS
    payload = json.dumps(draft, ensure_ascii=False, default=str)
    try:
        _conn().setex(key(token), seconds, payload)
    except Exception as exc:  # noqa: BLE001
        raise DraftStoreError(f"草稿存储不可用（Redis）：{exc}") from exc


def get(token: str) -> dict | None:
    """读取草稿；不存在返回 None，Redis 异常抛错。"""
    try:
        raw = _conn().get(key(token))
    except Exception as exc:  # noqa: BLE001
        raise DraftStoreError(f"草稿存储不可用（Redis）：{exc}") from exc
    if raw is None:
        return None
    try:
        return json.loads(raw)
    except (TypeError, ValueError) as exc:
        raise DraftStoreError(f"草稿数据损坏：{exc}") from exc


def delete(token: str) -> None:
    try:
        _conn().delete(key(token))
    except Exception as exc:  # noqa: BLE001
        raise DraftStoreError(f"草稿存储不可用（Redis）：{exc}") from exc


def ttl(token: str) -> int:
    """返回剩余秒数；-2 不存在、-1 无过期（验收脚本用）。"""
    try:
        return int(_conn().ttl(key(token)))
    except Exception as exc:  # noqa: BLE001
        raise DraftStoreError(f"草稿存储不可用（Redis）：{exc}") from exc
