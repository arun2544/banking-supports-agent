# 🧠 Banking Agent Memory Architecture

### A persistent memory system for a secure AI-powered banking assistant.

The agent remembers useful user preferences across conversations, maintains recent conversation context, updates outdated information, and respects explicit forget requests.

**Short-term memory for conversation continuity. Long-term memory for persistent user knowledge.**

![Python](https://img.shields.io/badge/Python-3.12+-blue)
![LangGraph](https://img.shields.io/badge/LangGraph-Agent%20Orchestration-orange)
![SQLite](https://img.shields.io/badge/SQLite-Persistent%20Storage-blue)
![Groq](https://img.shields.io/badge/LLM-Groq-purple)
![Memory](https://img.shields.io/badge/Memory-Short--Term%20%7C%20Long--Term-green)

---

## Architecture

```mermaid
flowchart TD
    U([User Message]) --> A[Banking Agent]

    A --> C[Memory Context Builder]

    subgraph STM["SHORT-TERM MEMORY"]
        CP[LangGraph Checkpointer]
        H[Recent Messages]
        S[Conversation Summary]
        CP --> H
        CP --> S
        H --> DB1[(checkpoints.db)]
        S --> DB1
    end

    subgraph LTM["LONG-TERM MEMORY"]
        EX[Memory Extractor]
        MM[Memory Manager]
        SM[Semantic Memory]
        EM[Episodic Memory]
        MS[(Memory Store)]
        EX --> MM
        MM --> SM
        MM --> EM
        SM --> MS
        EM --> MS
    end

    subgraph RET["MEMORY RETRIEVAL"]
        KB[Knowledge Base]
        SR[Summary Retrieval]
        VS[Vector Search]
        KB --> VS
        SR --> VS
        VS --> DB2[(memory.db)]
    end

    DB1 --> C
    MS --> DB2
    DB2 --> C

    C --> CTX[Combined Context]
    CTX --> SP[Specialist Agent]
    SP --> LLM[Groq LLM]
    LLM --> R([Response to User])

    R -. New conversation data .-> EX
```

## 1. Short-Term Memory

Maintains conversational context using **LangGraph SQLite Checkpointer**.

| Component | Responsibility |
|---|---|
| Recent Messages | Retains recent conversation turns |
| Conversation Summary | Compresses older conversation history |
| SQLite Checkpointer | Persists conversation state |

**Database:** `checkpoints.db`

- Conversation state persists across application restarts.
- Uses `user_id` and `session_id` to separate conversations.
- Older messages are summarized when the configured history limit is reached.
- Recent messages are retained alongside the summary.

## 2. Long-Term Memory

Stores useful information that should remain available across different sessions.

| Memory Type | Purpose | Example |
|---|---|---|
| Semantic | User facts and preferences | Preferred language: English |
| Episodic | Relevant past interactions | Previously discussed a transaction |

### Memory Lifecycle

```mermaid
flowchart TD
    A[Conversation Turn] --> B[Memory Extractor]
    B --> C[Candidate Memories]
    C --> D[Memory Manager]

    D --> E{Operation}

    E -->|Create| F[Store New Memory]
    E -->|Read| G[Retrieve Relevant Memory]
    E -->|Update| H[Supersede Old Record]
    E -->|Delete| I[Soft Delete Record]

    F --> DB[(memory.db)]
    H --> DB
    I --> DB
    G --> DB
```

## 3. Memory CRUD Operations

| Operation | Implementation |
|---|---|
| Create | Extract and store useful information |
| Read | Retrieve relevant active memories |
| Update | Supersede outdated records |
| Delete | Soft-delete memories on user request |

### Example: User Preference

**Create**

User: `My preferred language is English.`

Stored memory:

```text
key: preferred_language
type: semantic
content: English
status: active
```

**Update**

User: `My preferred language is Hindi.`

The previous record is superseded, and the new preference becomes active.

**Delete**

User: `Forget my preferred language.`

The matching memory is soft-deleted and excluded from active retrieval.

## 4. Context Retrieval

Before generating a response, the Memory Context Builder gathers:

1. Recent conversation messages.
2. Conversation summary.
3. Relevant long-term user memories.
4. Relevant knowledge-base information.
5. Relevant stored summaries.

The combined context is passed to the specialist agent and Groq LLM.

## 5. Storage Design

| Database | Responsibility |
|---|---|
| `checkpoints.db` | Conversation history, summaries, and graph state |
| `memory.db` | Long-term memories, knowledge vectors, summary vectors, and tool logs |

SQLite provides persistent local storage for both memory layers.

## 6. Key Capabilities

- **Cross-session persistence:** Recall useful information in new conversations.
- **User isolation:** Keep each user's memory separate.
- **Memory updates:** Replace outdated preferences with newer information.
- **Forget requests:** Support user-controlled memory deletion.
- **Context-aware retrieval:** Combine short-term and long-term context.
- **Conversation summarization:** Retain important context without keeping the entire history in every prompt.

---

## Tech Stack

| Technology | Usage |
|---|---|
| Python | Core implementation |
| LangGraph | Agent orchestration and checkpointing |
| LangChain | LLM integration |
| Groq | LLM inference |
| SQLite | Persistent memory storage |
| Sentence Transformers | Text embeddings and similarity retrieval |

---

**Design principle:** Keep conversation state separate from persistent user knowledge, retrieve only relevant context, and give users control over their stored memories.
