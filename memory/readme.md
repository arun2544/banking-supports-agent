# Banking Agent Memory Architecture

```mermaid
Persistent, user-isolated memory for a multi-agent banking assistant built with Python, LangGraph, LangChain, Groq, FastAPI, and SQLite.
```

## Architecture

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

    L --> SEM[Semantic Memory]
    L --> EPI[Episodic Memory]
    L --> PRO[Procedural Memory]
```

## Memory Storage Schema

All long-term memory types are stored in a single SQLite table: `memories`.

| Memory Type | Key                   | Content                                |
| ----------- | --------------------- | -------------------------------------- |
| Semantic    | `preferred_language`  | User prefers English                   |
| Semantic    | `preferred_framework` | User prefers FastAPI                   |
| Episodic    | `NULL`                | Asked about a previous transaction     |
| Episodic    | `NULL`                | Asked about account statement          |
| Procedural  | `response_style`      | Keep responses short and simple        |
| Procedural  | `banking_safety`      | Never disclose another customer's data |

**Storage design:**

- Semantic: key-based upsert.
- Episodic: individual records with timestamps and duplicate detection.
- Procedural: key-based upsert.
- Every record is scoped by `user_id`.

## SQLite Table

`memories` stores:

`id`, `user_id`, `type`, `key`, `content`, `tags`, `importance`, `confidence`, `source`, `status`, `supersedes`, `created_at`, `updated_at`, `last_accessed`, `access_count`, `expires_at`.

## Technology Stack

Python · LangGraph · LangChain · Groq · FastAPI · SQLite · Sentence Transformers
