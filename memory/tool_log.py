from .config import cfg

"""Tool Log: offload LARGE tool outputs from the context window into SQL.
Unlike the notebook, small outputs are NOT offloaded: a banking agent needs exact figures, and a
150-char preview of a balance/transaction list would make it guess. Only bulky outputs are swapped for
a reference, and the agent can pull the full text back with the read_tool_log tool."""
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone




def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class ToolLog:
    def __init__(self, db_path: str | None = None):
        self.db_path = db_path or cfg.MEMORY_DB_PATH
        with self._conn() as c:
            c.executescript("""
                CREATE TABLE IF NOT EXISTS tool_log (
                    id TEXT PRIMARY KEY, user_id TEXT NOT NULL, thread_id TEXT NOT NULL,
                    tool_call_id TEXT, tool_name TEXT NOT NULL, tool_args TEXT, tool_output TEXT,
                    created_at TEXT NOT NULL, expires_at TEXT NOT NULL);
                CREATE INDEX IF NOT EXISTS idx_tool_log_user ON tool_log(user_id, thread_id);""")

    @contextmanager
    def _conn(self):
        conn = sqlite3.connect(self.db_path, timeout=10)
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def write(self, user_id, thread_id, tool_call_id, tool_name, tool_args, tool_output) -> str:
        lid = "log_" + uuid.uuid4().hex[:8]
        exp = (datetime.now(timezone.utc) + timedelta(hours=cfg.TOOL_LOG_TTL_HOURS)).isoformat(timespec="seconds")
        with self._conn() as c:
            c.execute("INSERT INTO tool_log VALUES (?,?,?,?,?,?,?,?,?)",
                      (lid, str(user_id), str(thread_id), tool_call_id, tool_name, tool_args, tool_output, _now(), exp))
        return lid

    def read(self, user_id, log_id) -> dict | None:
        with self._conn() as c:
            r = c.execute("SELECT id, tool_name, tool_args, tool_output FROM tool_log "
                          "WHERE id=? AND user_id=? AND expires_at>?", (log_id, str(user_id), _now())).fetchone()
        return dict(zip(("id", "tool_name", "tool_args", "tool_output"), r)) if r else None

    def purge(self) -> int:
        with self._conn() as c:
            return c.execute("DELETE FROM tool_log WHERE expires_at<=?", (_now(),)).rowcount

    def forget_user(self, user_id) -> int:
        with self._conn() as c:
            return c.execute("DELETE FROM tool_log WHERE user_id=?", (str(user_id),)).rowcount

    @staticmethod
    def compact_ref(log_id: str, tool_name: str, output: str, preview_chars: int = 300) -> str:
        preview = output[:preview_chars].replace("\n", " ")
        return (f"[Tool Log {log_id}] {tool_name} returned {len(output)} chars. Preview: {preview}... "
                f"Call read_tool_log('{log_id}') if you need the full output.")


#==============================================================================
