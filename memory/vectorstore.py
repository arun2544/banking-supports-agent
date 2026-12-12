from .config import cfg

"""A small 'vector-enabled SQL table' on SQLite (the banking project's stand-in for Oracle's OracleVS).
Rows hold text + JSON metadata + an embedding BLOB; search = cosine similarity + metadata filter.

scope="user"   -> every call MUST name a user_id; rows are invisible to other users.
scope="global" -> curated, non-personal content (FAQ knowledge base, tool definitions)."""
import json
import re
import sqlite3
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

import numpy as np



GLOBAL = "*"


@dataclass
class Document:
    page_content: str
    metadata: dict = field(default_factory=dict)
    id: str = ""


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _match(meta: dict, flt: dict | None) -> bool:
    """Mongo-style filter: {"k": v}, {"k": {"$eq"|"$ne"|"$gt"|"$in"|"$contains": x}}."""
    for k, cond in (flt or {}).items():
        v = meta.get(k)
        if isinstance(cond, dict):
            for op, x in cond.items():
                ok = {"$eq": lambda: v == x, "$ne": lambda: v != x,
                      "$gt": lambda: v is not None and v > x, "$in": lambda: v in x,
                      "$contains": lambda: v is not None and x in v}[op]()
                if not ok:
                    return False
        elif v != cond:
            return False
    return True


class SQLiteVectorStore:
    def __init__(self, table: str, embedder, db_path: str | None = None, scope: str = "user"):
        assert re.fullmatch(r"[a-z_]+", table) and scope in ("user", "global")
        self.table, self.embedder, self.scope = table, embedder, scope
        self.db_path = db_path or cfg.MEMORY_DB_PATH
        with self._conn() as c:
            c.executescript(f"""
                CREATE TABLE IF NOT EXISTS {table} (
                    id TEXT PRIMARY KEY, user_id TEXT NOT NULL, text TEXT NOT NULL,
                    metadata TEXT NOT NULL DEFAULT '{{}}', embedding BLOB NOT NULL,
                    created_at TEXT NOT NULL, expires_at TEXT);
                CREATE INDEX IF NOT EXISTS idx_{table}_user ON {table}(user_id);""")

    @contextmanager
    def _conn(self):
        conn = sqlite3.connect(self.db_path, timeout=10)
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _uid(self, user_id):
        if self.scope == "global":
            return GLOBAL
        if not user_id or user_id == GLOBAL:
            raise ValueError(f"{self.table}: user_id is required")
        return str(user_id)

    def add_texts(self, texts, metadatas=None, user_id=None, ttl_days=None) -> list[str]:
        uid = self._uid(user_id)
        metadatas = metadatas or [{} for _ in texts]
        vecs = self.embedder.embed_documents(list(texts))
        exp = (datetime.now(timezone.utc) + timedelta(days=ttl_days)).isoformat(timespec="seconds") if ttl_days is not None else None
        ids = []
        with self._conn() as c:
            for t, m, v in zip(texts, metadatas, vecs):
                v = np.asarray(v, dtype=np.float32)
                v = v / (np.linalg.norm(v) or 1.0)
                i = uuid.uuid4().hex[:12]
                c.execute(f"INSERT INTO {self.table} VALUES (?,?,?,?,?,?,?)",
                          (i, uid, t, json.dumps(m), v.tobytes(), _now(), exp))
                ids.append(i)
        return ids

    def search(self, query: str, k: int = 3, filter: dict | None = None, user_id=None,
               min_score: float | None = None) -> list[tuple[Document, float]]:
        uid = self._uid(user_id)
        with self._conn() as c:
            rows = c.execute(f"SELECT id,text,metadata,embedding FROM {self.table} "
                             "WHERE user_id=? AND (expires_at IS NULL OR expires_at>?)", (uid, _now())).fetchall()
        rows = [(i, t, json.loads(m), e) for i, t, m, e in rows]
        rows = [r for r in rows if _match(r[2], filter)]
        if not rows:
            return []
        q = np.asarray(self.embedder.embed_query(query), dtype=np.float32)
        q = q / (np.linalg.norm(q) or 1.0)
        scores = np.stack([np.frombuffer(r[3], dtype=np.float32) for r in rows]) @ q
        out = [(Document(r[1], r[2], r[0]), float(s)) for r, s in zip(rows, scores)]
        out.sort(key=lambda x: x[1], reverse=True)
        if min_score is not None:
            out = [x for x in out if x[1] >= min_score]
        return out[:k]

    def similarity_search(self, query, k=3, filter=None, user_id=None) -> list[Document]:
        return [d for d, _ in self.search(query, k, filter, user_id)]

    def delete(self, user_id=None, filter: dict | None = None) -> int:
        uid = self._uid(user_id)
        with self._conn() as c:
            rows = c.execute(f"SELECT id, metadata FROM {self.table} WHERE user_id=?", (uid,)).fetchall()
            ids = [(i,) for i, m in rows if _match(json.loads(m), filter)]
            c.executemany(f"DELETE FROM {self.table} WHERE id=?", ids)
        return len(ids)

    def count(self, user_id=None) -> int:
        with self._conn() as c:
            return c.execute(f"SELECT COUNT(*) FROM {self.table} WHERE user_id=?", (self._uid(user_id),)).fetchone()[0]

    def purge_expired(self) -> int:
        with self._conn() as c:
            return c.execute(f"DELETE FROM {self.table} WHERE expires_at IS NOT NULL AND expires_at<=?", (_now(),)).rowcount



#==============================================================================
