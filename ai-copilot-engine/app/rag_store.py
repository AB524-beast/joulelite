import re
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "rag.db"

def init_rag_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS kb_documents (id TEXT PRIMARY KEY, tenant_code TEXT NOT NULL, title TEXT NOT NULL, created_at INTEGER NOT NULL)")
        conn.execute("CREATE TABLE IF NOT EXISTS kb_chunks (id TEXT PRIMARY KEY, doc_id TEXT NOT NULL, tenant_code TEXT NOT NULL, chunk_index INTEGER NOT NULL, content TEXT NOT NULL)")
        conn.execute("CREATE VIRTUAL TABLE IF NOT EXISTS kb_chunks_fts USING fts5(content, tokenize='unicode61')")
        conn.commit()

def ingest_document(doc_id: str, tenant_code: str, title: str, chunks: list[str], created_at: int) -> None:
    init_rag_db()
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("INSERT OR REPLACE INTO kb_documents VALUES (?, ?, ?, ?)", (doc_id, tenant_code, title, created_at))
        old_rows = conn.execute("SELECT rowid FROM kb_chunks WHERE doc_id = ? AND tenant_code = ?", (doc_id, tenant_code)).fetchall()
        for (rid,) in old_rows:
            conn.execute("DELETE FROM kb_chunks_fts WHERE rowid = ?", (rid,))
        conn.execute("DELETE FROM kb_chunks WHERE doc_id = ? AND tenant_code = ?", (doc_id, tenant_code))
        for idx, text in enumerate(chunks):
            cid = f"{tenant_code}:{doc_id}:{idx}"
            cur = conn.execute("INSERT INTO kb_chunks VALUES (?, ?, ?, ?, ?)", (cid, doc_id, tenant_code, idx, text))
            conn.execute("INSERT INTO kb_chunks_fts(rowid, content) VALUES (?, ?)", (cur.lastrowid, text))
        conn.commit()

def _fts_query(query: str) -> str:
    terms = re.findall(r"[A-Za-z0-9_]+", query.lower())
    return " OR ".join(f"{t}*" for t in terms)

def search_chunks(tenant_code: str, query: str, limit: int = 4) -> list[dict]:
    init_rag_db()
    cleaned = query.strip()
    if not cleaned:
        return []
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        fts_q = _fts_query(cleaned)
        if fts_q:
            try:
                rows = conn.execute(
                    "SELECT c.doc_id, c.id AS chunk_id, c.content, bm25(kb_chunks_fts) AS score "
                    "FROM kb_chunks_fts "
                    "JOIN kb_chunks c ON c.rowid = kb_chunks_fts.rowid "
                    "WHERE kb_chunks_fts MATCH ? AND c.tenant_code = ? "
                    "ORDER BY score LIMIT ?",
                    (fts_q, tenant_code, limit),
                ).fetchall()
                if rows:
                    return [dict(r) for r in rows]
            except sqlite3.OperationalError:
                pass
        terms = re.findall(r"[A-Za-z0-9_]+", cleaned.lower()) or [cleaned.lower()]
        clauses = " OR ".join("lower(content) LIKE ?" for _ in terms)
        params = [tenant_code, *(f"%{t}%" for t in terms), limit]
        rows = conn.execute(
            f"SELECT doc_id, id AS chunk_id, content, 0.0 AS score FROM kb_chunks WHERE tenant_code = ? AND ({clauses}) LIMIT ?",
            params,
        ).fetchall()
        return [dict(r) for r in rows]



def format_rag_context(tenant_code: str, query: str, limit: int = 4) -> tuple[str, list[dict]]:
    hits = search_chunks(tenant_code, query, limit=limit)
    if not hits:
        return "", []
    lines = [f"[{h['chunk_id']}] {h['content']}" for h in hits]
    return "\n".join(lines), hits
