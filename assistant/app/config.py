"""配置：环境变量优先，缺省值对齐本机现状。

可选地从 assistant/.env 加载（换机器 / 长期开发用）。.env 不存在、
或没装 python-dotenv 时静默跳过，保证「纯环境变量」也能跑；
load_dotenv 默认不覆盖已存在的变量，所以显式 export / $env: 始终优先。
"""
from __future__ import annotations

import os

try:  # 可选依赖：没有也不影响启动
    from dotenv import load_dotenv as _load_dotenv

    _load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))
except Exception:  # noqa: BLE001 - 缺包 / 权限 / 坏文件都不该阻止服务启动
    pass


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


# ---- MySQL ----
DB_HOST = os.getenv("ERP_DB_HOST", "127.0.0.1")
DB_PORT = _int("ERP_DB_PORT", 3306)
DB_USER = os.getenv("ERP_DB_USER", "ruoyi")
DB_PASSWORD = os.getenv("ERP_DB_PASSWORD", "ruoyi123")
DB_NAME = os.getenv("ERP_DB_NAME", "ry-erp")

# ---- RuoYi 后端 ----
ERP_BASE_URL = os.getenv("ERP_BASE_URL", "http://127.0.0.1:8080")
ERP_CLIENT_ID = os.getenv("ERP_CLIENT_ID", "e5cd7e4891bf95d1d19206ce24a7b32e")

# ---- DeepSeek ----
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "").strip()
DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
LLM_TIMEOUT = _int("LLM_TIMEOUT", 60)

# ---- 助理侧鉴权（M2-06）----
# 必须与后端 application.yml 的 sa-token.jwt-secret-key 一致；换密钥时两边同步
ERP_JWT_SECRET = os.getenv("ERP_JWT_SECRET", "abcdefghijklmnopqrstuvwxyz").strip()
# CORS 白名单（逗号分隔）；单人自用 + 本机前后端分离，不再放开 *
ALLOWED_ORIGINS = [
    x.strip() for x in os.getenv(
        "ALLOWED_ORIGINS",
        "http://localhost,http://127.0.0.1,"
        "http://localhost:80,http://127.0.0.1:80,"
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:8081,http://127.0.0.1:8081",
    ).split(",") if x.strip()
]
# 调试端点默认关闭；仅本地联调时显式 ENABLE_DEBUG_TOOLS=1 开启
ENABLE_DEBUG_TOOLS = os.getenv("ENABLE_DEBUG_TOOLS", "0").strip() == "1"
TOKEN_CACHE_TTL = _int("TOKEN_CACHE_TTL", 30)

# ---- Redis 草稿存储（M3-01）----
# 缺省值对齐后端 application-dev.yml 的 spring.data.redis（实测 6379 需密码）
REDIS_HOST = os.getenv("REDIS_HOST", "127.0.0.1")
REDIS_PORT = _int("REDIS_PORT", 6379)
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD", "ruoyi123")
REDIS_DB = _int("REDIS_DB", 0)
REDIS_TIMEOUT = _int("REDIS_TIMEOUT", 1)
DRAFT_KEY_PREFIX = os.getenv("DRAFT_KEY_PREFIX", "erp-ai:draft:")

# ---- Agent ----
MAX_STEPS = _int("AGENT_MAX_STEPS", 6)
RAG_TOP_K = _int("RAG_TOP_K", 5)
# 相关性闸门：命中的不同查询词元数低于此值判为 weak（字面撞词，不是依据）
# 取值依据 scripts/eval_rag.py 实测：18 道文档题 gold 命中词元 ≥2，5 道库外题最高仅 1
RAG_MIN_MATCH_TERMS = _int("RAG_MIN_MATCH_TERMS", 2)
DRAFT_TTL_SECONDS = _int("DRAFT_TTL_SECONDS", 900)


def llm_enabled() -> bool:
    return bool(DEEPSEEK_API_KEY)
