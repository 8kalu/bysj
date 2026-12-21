"""助理侧身份校验（M2-06）。

两层防线，缺一不可：

1. 本地 HS256 验签 —— 实测后端 RuoYi-Vue-Plus 的 Sa-Token JWT 是标准
   ``base64url(header).base64url(payload).base64url(hmac_sha256(secret, "h.p"))``，
   密钥是 application.yml 的 ``sa-token.jwt-secret-key``。零成本挡住伪造 token。
2. ERP 活跃校验 —— Sa-Token 的 JWT payload **没有 exp**，过期/踢下线由 ERP + Redis
   管理。只验签挡不住「已退出登录但签名仍合法」的 token，因此让权威方 ERP 再确认一次。

活跃校验结果按 token 缓存 TOKEN_CACHE_TTL 秒，避免每次对话都翻倍 ERP 请求。
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time

import httpx

from . import config

# token 哈希 -> (校验通过时间戳, payload)
_CACHE: dict[str, tuple[float, dict]] = {}


def _b64decode(part: str) -> bytes:
    return base64.urlsafe_b64decode(part + "=" * (-len(part) % 4))


def verify_signature(token: str) -> dict | None:
    """校验签名并返回 payload；失败返回 None（不抛异常，便于统一 401）。"""
    if not config.ERP_JWT_SECRET:
        return None
    parts = (token or "").split(".")
    if len(parts) != 3:
        return None
    header_b64, payload_b64, signature = parts
    try:
        header = json.loads(_b64decode(header_b64))
        payload = json.loads(_b64decode(payload_b64))
    except Exception:  # noqa: BLE001
        return None
    if header.get("alg") != "HS256" or not isinstance(payload, dict):
        return None
    signing_input = f"{header_b64}.{payload_b64}".encode()
    expected = base64.urlsafe_b64encode(
        hmac.new(config.ERP_JWT_SECRET.encode(), signing_input, hashlib.sha256).digest()
    ).decode().rstrip("=")
    if not hmac.compare_digest(expected, signature):
        return None
    return payload


async def verify_erp_active(token: str) -> bool:
    """让 ERP 确认该 token 的会话仍然有效（Sa-Token 过期 / 退出登录由它管）。"""
    headers = {"Authorization": f"Bearer {token}", "clientid": config.ERP_CLIENT_ID}
    try:
        async with httpx.AsyncClient(base_url=config.ERP_BASE_URL, timeout=5,
                                     trust_env=False) as client:
            resp = await client.get("/erp/item/list",
                                    params={"pageNum": 1, "pageSize": 1}, headers=headers)
        body = resp.json()
        # 401 = Sa-Token 判定未登录 / 会话已失效；403 只是没权限，身份仍然有效，不应挡住
        return resp.status_code == 200 and body.get("code") not in (None, 401)
    except Exception:  # noqa: BLE001
        # ERP 不可用时 fail-closed，不允许带着无法确认身份的 token 继续
        return False


async def verify_token(token: str) -> dict | None:
    """完整校验：签名 + ERP 活跃状态（带短 TTL 缓存）。"""
    payload = verify_signature(token)
    if payload is None:
        return None
    key = hashlib.sha256(token.encode()).hexdigest()
    now = time.time()
    cached = _CACHE.get(key)
    if cached and now - cached[0] < config.TOKEN_CACHE_TTL:
        return payload
    if not await verify_erp_active(token):
        _CACHE.pop(key, None)
        return None
    _CACHE[key] = (now, payload)
    return payload


def user_id(payload: dict | None) -> int | None:
    if not payload:
        return None
    try:
        return int(payload.get("userId") or 0) or None
    except (TypeError, ValueError):
        return None


def dept_id(payload: dict | None) -> int | None:
    if not payload:
        return None
    try:
        return int(payload.get("deptId") or 0) or None
    except (TypeError, ValueError):
        return None


def is_admin(payload: dict | None) -> bool:
    return bool(payload and str(payload.get("userName") or "").lower() == "admin")
