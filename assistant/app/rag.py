"""检索层：抽象成接口，默认实现是 MySQL ngram 全文检索。

设计要点：
- 上层 Agent 只依赖 `retriever.search(query, top_k)`，不感知底层实现
- 以后接 embedding，只换一个实现类，不动 Agent
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Protocol

from . import config, db


@dataclass
class Hit:
    chunk_id: int
    doc_id: int
    doc_title: str
    clause_no: str
    clause_path: str
    title: str
    page_no: int | None
    anchor: str
    score: float
    snippet: str

    def to_dict(self) -> dict:
        return asdict(self)


class Retriever(Protocol):
    def search(self, query: str, top_k: int = 5) -> list[Hit]: ...

    def get_chunk(self, chunk_id: int) -> dict | None: ...


class MysqlNgramRetriever:
    """MySQL 8 ngram 全文检索实现。

    中文按 2-gram 切分（由服务器变量 ngram_token_size 控制，默认 2），
    不需要额外分词服务，也不需要向量库。
    """

    _SEARCH_SQL = """
        select c.id, c.doc_id, d.title as doc_title, c.clause_no, c.clause_path,
               c.title, c.page_no, c.anchor, c.content,
               match(c.title, c.content) against (%s in natural language mode) as score
        from kb_chunk c
        join kb_doc d on d.id = c.doc_id and d.del_flag = '0'
        where match(c.title, c.content) against (%s in natural language mode)
        order by score desc
        limit %s
    """

    # 全文检索召回为空时的兜底（例如查询词太短被 ngram 忽略）
    _FALLBACK_SQL = """
        select c.id, c.doc_id, d.title as doc_title, c.clause_no, c.clause_path,
               c.title, c.page_no, c.anchor, c.content, 0.0 as score
        from kb_chunk c
        join kb_doc d on d.id = c.doc_id and d.del_flag = '0'
        where c.content like %s or c.title like %s
        limit %s
    """

    def search(self, query: str, top_k: int | None = None) -> list[Hit]:
        q = (query or "").strip()
        if not q:
            return []
        k = top_k or config.RAG_TOP_K
        rows = db.query(self._SEARCH_SQL, (q, q, k))
        if not rows:
            like = f"%{q}%"
            rows = db.query(self._FALLBACK_SQL, (like, like, k))
        return [
            Hit(
                chunk_id=r["id"],
                doc_id=r["doc_id"],
                doc_title=r["doc_title"],
                clause_no=r["clause_no"] or "",
                clause_path=r["clause_path"] or "",
                title=r["title"] or "",
                page_no=r["page_no"],
                anchor=r["anchor"] or "",
                score=float(r["score"] or 0),
                snippet=_snippet(r["content"], q),
            )
            for r in rows
        ]

    def get_chunk(self, chunk_id: int) -> dict | None:
        rows = db.query(
            """
            select c.id, c.doc_id, d.title as doc_title, d.doc_code,
                   c.clause_no, c.clause_path, c.title, c.page_no, c.anchor, c.content
            from kb_chunk c join kb_doc d on d.id = c.doc_id
            where c.id = %s
            """,
            (chunk_id,),
        )
        return rows[0] if rows else None


def _snippet(text: str, query: str, width: int = 120) -> str:
    """在正文里截取命中词附近的一段，供前端引用卡片展示。"""
    text = (text or "").strip()
    if not text:
        return ""
    idx = text.find(query)
    if idx < 0 and len(query) > 2:
        idx = text.find(query[:2])
    if idx < 0:
        return text[:width] + ("…" if len(text) > width else "")
    start = max(0, idx - width // 3)
    end = min(len(text), start + width)
    prefix = "…" if start > 0 else ""
    suffix = "…" if end < len(text) else ""
    return f"{prefix}{text[start:end]}{suffix}"


retriever: Retriever = MysqlNgramRetriever()
