# Memory Architecture

A persistent memory system for the Banking Support Agent, built with **LangGraph, SQLite, and Groq**.

It combines short-term conversational memory with long-term user memory to maintain context across conversations while keeping each user's data isolated.

## Architecture Overview

```mermaid
flowchart TD
    U([User Query]) --> A[LangGraph Banking Agent]

    A --> MB[Memory Context Builder]

    subgraph STM["SHORT-TERM MEMORY"]
        CP[SQLite Checkpointer]
        H[Recent Messages]
        S[Conversation Summary]
        CP --> H
        CP --> S
        H --> CDB[(checkpoints.db)]
        S --> CDB
    end

    subgraph LTM["LONG-TERM MEMORY"]
        MM[Memory Manager]
        EX[Memory Extractor]
        SM[Semantic Memory]
        EM[Episodic Memory]
        MS[(SQLite Memory Store)]
        EX --> MM
        MM --> SM
        MM --> EM
        SM --> MS
        EM --> MS
    end

    subgraph RET["ADDITIONAL RETRIEVAL"]
        KB[Knowledge Base]
        SR[Summary Retrieval]
        VL[Vector Search]
        KB --> VL
        SR --> VL
        VL --> MDB[(memory.db)]
    end

    CDB --> MB
    MS --> MDB
    MDB --> MB

    MB --> CTX[Combined Context]
    CTX --> SP[Specialist Agent]
    SP --> LLM[Groq LLM]
    LLM --> R([Response])

    R -.-> EX
```

## 1. Short-Term Memory

**Purpose:** Maintain the current conversation context.

Implemented using LangGraph's SQLite Checkpointer.

| Component | Responsibility |
|---|---|
| SQLite Checkpointer | Persists conversation state |
| Recent Messages | Retains recent user and assistant messages |
| Conversation Summary | Compresses older conversation history |

**Storage:** `checkpoints.db`

- Maintains conversation history across requests.
- Uses `user_id` and `session_id` to isolate conversations.
- Summarizes older messages when the history exceeds the configured limit.
- Retains recent messages alongside the summary.

## 2. Long-Term Memory

**Purpose:** Remember useful information across different conversations.

The Memory Manager handles memory extraction, storage, retrieval, updates, and deletion.

| Memory Type | Stores |
|---|---|
| Semantic | User preferences and persistent facts |
| Episodic | Relevant information from past interactions |

### Memory Lifecycle

```mermaid
flowchart TD
    A[Conversation Turn] --> B[Memory Extractor]
    B --> C[Candidate Memories]
    C --> D[Memory Manager]
    D --> E{Memory Operation}

    E -->|Add| F[Store Memory]
    E -->|Update| G[Supersede Old Memory]
    E -->|Delete| H[Soft Delete Memory]

    F --> I[(memory.db)]
    G --> I
    H --> I
```

## 3. Memory CRUD Operations

The Memory Manager supports the following operations:

| Operation | Description |
|---|---|
| **Create** | Extracts and stores useful information |
| **Read** | Retrieves relevant memories for a user |
| **Update** | Updates an existing memory and supersedes its previous version |
| **Delete** | Soft-deletes memories when a user requests forgetting |

### Example

A user says:

`My preferred language is English.`

The system stores:

- Key: `preferred_language`
- Type: `semantic`
- Content: `English`

Later, the user says:

`My preferred language is Hindi.`

The previous record is superseded, and the new preference becomes active.

If the user says:

`Forget my preferred language.`

The corresponding active memory is deleted from retrieval.

## 4. Memory Retrieval

Before generating a response, the Memory Context Builder gathers relevant information from:

1. Short-term conversation history.
2. Long-term user memories.
3. Knowledge base.
4. Relevant conversation summaries.

