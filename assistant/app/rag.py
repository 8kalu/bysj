"""检索层：抽象成接口，默认实现是 MySQL ngram 全文检索。

设计要点：
- 上层 Agent 只依赖 `retriever.search(query, top_k)`，不感知底层实现
- 以后接 embedding，只换一个实现类，不动 Agent
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Protocol
from unicodedata import normalize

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
    matched_terms: int = 0
    confidence: str = "strong"
    doc_type: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


# ---------------------------------------------------------------- 相关性闸门
#
# 问题背景（2026-11-11 评测实测）：ngram 是字面匹配，一个 2-gram 撞词就能拿到
# 不为 0 的 BM25 分——「人民法院」撞「人民币汇率」、「补货流程」撞「注册流程」、
# 「申请准入」撞「CE 认证怎么申请」。这类命中给模型当依据就会编答案。
#
# 因此不按绝对分数过滤（实测分数不可比：无关题 3.9 高于合法题 2.13），
# 改用「命中了几个不同的查询词元」；不足 MIN_MATCH_TERMS 只打 confidence=weak，
# 保留为可核对的候选。生成答案只使用强匹配条款。

_STOP_CHARS = set("的了吗呢是在和与及或我你他她它们这那个一不有要请问下给多少怎么什么哪些哪个如何为什么可以需要应该把被对从向就还也都而但")

# 公开制度库中的证据必须处于有效期内。原文与搜索共用同一条件。
_ACTIVE_DOC = """d.del_flag = '0' and d.status = '0'
    and (d.effective_date is null or d.effective_date <= current_date)
    and (d.expire_date is null or d.expire_date >= current_date)"""


def query_terms(query: str) -> set[str]:
    """查询切 2-gram（与 MySQL ngram_token_size=2 对齐），去掉含虚词的噪声词元。"""
    text = "".join(ch for ch in normalize("NFKC", query or "").casefold() if ch.isalnum() or ch == ".")
    grams = {text[i:i + 2] for i in range(len(text) - 1)}
    return {g for g in grams if not (set(g) & _STOP_CHARS)}


def _matched_terms(terms: set[str], text: str) -> int:
    normalized = normalize("NFKC", text).casefold()
    return sum(1 for term in terms if term in normalized)


class Retriever(Protocol):
    def search(self, query: str, top_k: int | None = None, *, doc_type: str | None = None,
               doc_title: str | None = None) -> list[Hit]: ...

    def get_chunk(self, chunk_id: int) -> dict | None: ...


class MysqlNgramRetriever:
    """MySQL 8 ngram 全文检索实现。

    中文按 2-gram 切分（由服务器变量 ngram_token_size 控制，默认 2），
    不需要额外分词服务，也不需要向量库。
    """

    _SCOPE = "(%s is null or d.doc_type = %s) and (%s is null or instr(d.title, %s) > 0)"

    _SEARCH_SQL = f"""
        select c.id, c.doc_id, d.title as doc_title, d.doc_type, c.clause_no, c.clause_path,
               c.title, c.page_no, c.anchor, c.content,
               match(c.title, c.content) against (%s in natural language mode) as score
        from kb_chunk c
        join kb_doc d on d.id = c.doc_id
        where {_ACTIVE_DOC} and {_SCOPE} and match(c.title, c.content) against (%s in natural language mode)
        order by score desc, c.id
        limit %s
    """

    # 全文检索召回为空时的兜底（例如查询词太短被 ngram 忽略）
    _FALLBACK_SQL = f"""
        select c.id, c.doc_id, d.title as doc_title, d.doc_type, c.clause_no, c.clause_path,
               c.title, c.page_no, c.anchor, c.content, 0.0 as score
        from kb_chunk c
        join kb_doc d on d.id = c.doc_id
        where {_ACTIVE_DOC} and {_SCOPE} and (instr(c.content, %s) > 0 or instr(c.title, %s) > 0)
        order by c.id
        limit %s
    """

    def search(self, query: str, top_k: int | None = None, *, doc_type: str | None = None,
               doc_title: str | None = None) -> list[Hit]:
        q = (query or "").strip()
        if not q:
            return []
        k = max(1, min(top_k or config.RAG_TOP_K, 20))
        scope = (doc_type, doc_type, doc_title, doc_title)
        rows = db.query(self._SEARCH_SQL, (q, *scope, q, k))
        if not rows:
            rows = db.query(self._FALLBACK_SQL, (*scope, q, q, k))

        terms = query_terms(q)
        # 查询本身词元太少（如两个字的短词）时无法要求「两个不同词元」，退化为要求全部命中
        need = min(config.RAG_MIN_MATCH_TERMS, len(terms)) if terms else 0

        hits: list[Hit] = []
        for r in rows:
            text = f"{r.get('title') or ''}{r.get('content') or ''}"
            matched = _matched_terms(terms, text) if terms else 0
            hits.append(Hit(
                chunk_id=r["id"],
                doc_id=r["doc_id"],
                doc_title=r["doc_title"],
                doc_type=r["doc_type"] or "",
                clause_no=r["clause_no"] or "",
                clause_path=r["clause_path"] or "",
                title=r["title"] or "",
                page_no=r["page_no"],
                anchor=r["anchor"] or "",
                score=float(r["score"] or 0),
                snippet=_snippet(r["content"], q),
                matched_terms=matched,
                confidence="strong" if matched >= max(need, 1) else "weak",
            ))
        return hits

    def get_chunk(self, chunk_id: int) -> dict | None:
        rows = db.query(
            f"""
            select c.id, c.doc_id, d.title as doc_title, d.doc_code, d.doc_type,
                   c.clause_no, c.clause_path, c.title, c.page_no, c.anchor, c.content,
                   d.effective_date, d.expire_date
            from kb_chunk c join kb_doc d on d.id = c.doc_id
            where c.id = %s and {_ACTIVE_DOC}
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


def confidence_of(hits: list[Hit]) -> str:
    """整批检索结果的可信度：有 strong 即 strong，只有 weak 记 weak，空则 none。"""
    if not hits:
        return "none"
    return "strong" if any(h.confidence == "strong" for h in hits) else "weak"


retriever: Retriever = MysqlNgramRetriever()
