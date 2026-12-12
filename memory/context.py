from .config import cfg
from .llm import get_llm

"""Context engineering helpers: measure the window, compress it, and track growth."""
import json

from langchain_core.messages import HumanMessage, SystemMessage





def calculate_context_usage(context: str, model: str | None = None) -> dict:
    """Rough usage: ~4 chars per token. Keys are relied on by the graph nodes."""
    import os
    model = model or os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
    tokens = len(context) // 4
    mx = cfg.MODEL_TOKEN_LIMITS.get(model, cfg.DEFAULT_TOKEN_LIMIT)
    return {"tokens": tokens, "max": mx, "percent": round(tokens / mx * 100, 1)}


SUMMARY_PROMPT = """You are a context-compression assistant for a READ-ONLY banking support chat.
Compress the conversation below into 4-7 short bullet points.

Preserve: the user's goal and constraints; what was already answered (topics, not exact figures);
important entities (account type, card type, product names); unresolved questions or next actions;
stated preferences.
Do NOT include account numbers, card numbers, balances, amounts, OTP/PIN or personal identifiers
(they can be re-fetched with tools). Be faithful: add no new facts.

Existing summary (may be empty):
{prior}

Conversation:
{content}

Return ONLY JSON: {{"summary": "<bullets as one string>", "description": "<label, max 12 words>"}}"""


def summarise_context_window(content: str, prior: str = "", llm=None) -> dict:
    """Compress text into {summary, description}. One LLM call (the notebook uses two)."""
    llm = llm or get_llm()
    prompt = SUMMARY_PROMPT.format(prior=prior or "(none)", content=content[:6000])
    txt = llm.invoke([SystemMessage(content="You compress chat context faithfully."),
                      HumanMessage(content=prompt)]).content
    try:
        d = json.loads(txt[txt.find("{"): txt.rfind("}") + 1])
        summary, desc = str(d["summary"]), str(d.get("description", "")).strip()
    except Exception:
        summary, desc = txt.strip(), ""
    return {"summary": summary, "description": desc or " ".join(summary.split()[:12])}


class ContextTracker:
    """Records estimated tokens per graph run so you can plot flat (engineered) vs growing (naive) curves."""
    def __init__(self):
        self.history: list[tuple[str, int]] = []

    def record(self, label: str, tokens: int):
        self.history.append((label, tokens))


tracker = ContextTracker()


def plot_context_growth(engineered: list[int], naive: list[int], path: str = "context_growth.png"):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.figure(figsize=(8, 3.5))
    plt.plot(range(1, len(engineered) + 1), engineered, marker="o", label="With memory + context engineering")
    plt.plot(range(1, len(naive) + 1), naive, marker="s", label="Naive")
    plt.xlabel("Iteration"); plt.ylabel("Estimated tokens"); plt.legend(); plt.tight_layout()
    plt.savefig(path)
    return path


#==============================================================================
