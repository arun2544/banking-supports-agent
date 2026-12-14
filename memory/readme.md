# Banking Agent Memory Architecture

Persistent, user-isolated memory for a secure, multi-agent banking assistant built with LangGraph, LangChain, Groq, and SQLite.

**The agent remembers. The user stays in control.**

## Memory Architecture

```mermaid
flowchart TB
    U([User Query]) --> R[Memory Retrieval]

    R --> S[Short-Term Memory]
    R --> L[Long-Term Memory]

    S --> C[Context Assembly]
    L --> C

    C --> A[Banking AI Agent]
    A --> O([Response])

    A --> E[Memory Update]
    E --> L

    S --> DB1[(checkpoints.db)]
    L --> DB2[(memory_v2.db)]

    L --> SEM[Semantic Memory]
    L --> EPI[Episodic Memory]
    L --> PRO[Procedural Memory]
```

## Memory Types

### 1. Short-Term Memory
- Maintains recent conversation history.
- Uses LangGraph checkpointing.
- Summarizes longer conversations.
- Retains recent raw messages after summarization.

### 2. Semantic Memory
- Stores user preferences and important facts.
- Supports updating existing memories.
- Retrieves relevant information for future responses.

### 3. Episodic Memory
- Stores relevant past interactions.
- Uses similarity-based deduplication.
- Supports relevance and recency-based retrieval.

### 4. Procedural Memory
- Stores reusable instructions and behavioral rules.
- Supports keyed updates.
- Includes banking safety rules and agent guidelines.

## Memory Management

The memory system supports:

- Create and retrieve memories.
- Update existing preferences.
- Deduplicate similar episodic memories.
- Forget stored user memories.
- Reject sensitive information.
- Maintain user-level data isolation.
- Track processed conversations to prevent duplicate extraction.

## Storage Configuration

| Database | Responsibility |
|---|---|
| `memory_v2.db` | Long-term memory (configured through environment variables) |
| `checkpoints.db` | LangGraph short-term conversation state |

Configuration is managed through `memory/config.py` and environment variables.

## Retrieval and Maintenance

- Relevance, recency, and importance-based scoring.
- Configurable memory limits.
- Episodic memory expiration.
- Soft deletion and retention policies.
- Conversation summarization and checkpointing.

## Testing

The memory test suite verifies:

- Memory creation and retrieval.
- User isolation.
- Semantic and procedural memory updates.
- Episodic deduplication.
- Sensitive-memory rejection.
- Extraction checkpointing and idempotency.
- Retrieval relevance.
- User-specific memory deletion.

**Latest verification:** 8 memory tests passed.

## Technology Stack

Python · LangGraph · LangChain · Groq · FastAPI · SQLite · Sentence Transformers

---

**Building secure AI agents with persistent, user-isolated, and controllable memory.**
