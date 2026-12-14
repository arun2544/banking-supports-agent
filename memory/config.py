import types
"""Central knobs for the memory system. Override via environment variables."""
import os

MEMORY_DB_PATH = os.getenv("BANKING_MEMORY_DB_PATH", os.getenv("MEMORY_DB_PATH", "./memory.db"))          # long-term memory (separate from banking.db)
CHECKPOINT_DB_PATH = os.getenv("CHECKPOINT_DB_PATH", "./checkpoints.db")  # LangGraph short-term state

# --- short-term / summary memory ---
MAX_MESSAGES = 12          # summarize when a thread grows beyond this
KEEP_LAST = 6              # raw messages kept after summarizing
CHECKPOINT_RETENTION_DAYS = 14

# --- long-term memory ---
CORE_LIMIT = 8             # always-injected profile/preference memories
RETRIEVE_K = 4             # episodic memories injected per turn
MAX_MEMORIES_PER_USER = 200
MIN_IMPORTANCE_TO_STORE = 0.4
EPISODIC_TTL_DAYS = 180
SOFT_DELETE_GRACE_DAYS = 30
SUPERSEDED_RETENTION_DAYS = 90
DECAY_ARCHIVE_AGE_DAYS = 90
DECAY_ARCHIVE_SCORE = 0.15
CONSOLIDATE_MIN_COUNT = 5
CONSOLIDATE_OLDER_THAN_DAYS = 30
MAX_MEMORY_CHARS = 300

# --- retrieval scoring: score = W_REL*relevance + W_REC*recency + W_IMP*importance ---
W_REL, W_REC, W_IMP = 0.5, 0.2, 0.3
RECENCY_HALF_LIFE_DAYS = 30

# --- procedural memory: global rules the agents should follow (learned from evals / feedback) ---
GLOBAL_PLAYBOOK = [
    "Never ask for or repeat OTPs, PINs, CVV, passwords or full card numbers.",
    "If a transaction is flagged suspicious, advise contacting the bank's official helpline; do not speculate about fraud.",
    "Banking is read-only here: politely decline transfers, payments and account changes.",
]

# ================= Notebook-style memory types (vector-backed) =================
MODEL_TOKEN_LIMITS = {"openai/gpt-oss-20b": 128000, "openai/gpt-oss-120b": 128000,
                      "llama-3.3-70b-versatile": 128000, "llama-3.1-8b-instant": 128000}
DEFAULT_TOKEN_LIMIT = 128000
COMPACT_PERCENT = 70            # summarize when context passes this % of the window
OFFLOAD_MIN_CHARS = 1500        # only big tool outputs are offloaded (small ones pass through intact)
TOOL_LOG_TTL_HOURS = 24         # raw tool output may contain financial data -> keep it short-lived
SUMMARY_TTL_DAYS = 7            # archived session transcripts
KB_TOP_K = 3
EMBEDDING_MODEL = "sentence-transformers/paraphrase-mpnet-base-v2"   # same model as the workshop notebook

# Compatibility object replacing the original `from . import config as cfg` imports.
cfg = types.SimpleNamespace(**{name: value for name, value in globals().copy().items() if name.isupper()})


#==============================================================================

