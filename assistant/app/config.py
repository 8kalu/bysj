"""配置：全部走环境变量，缺省值对齐本机现状。"""
from __future__ import annotations

import os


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

# ---- Agent ----
MAX_STEPS = _int("AGENT_MAX_STEPS", 6)
RAG_TOP_K = _int("RAG_TOP_K", 5)
DRAFT_TTL_SECONDS = _int("DRAFT_TTL_SECONDS", 900)


def llm_enabled() -> bool:
    return bool(DEEPSEEK_API_KEY)
