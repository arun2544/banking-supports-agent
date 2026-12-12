# Banking AI – Memory Architecture

The Banking Support Assistant uses a hybrid memory architecture built with **LangGraph, LangChain, Groq, and SQLite**.

It combines short-term conversational memory with long-term user memory to maintain context across conversations.

## Memory Architecture

```mermaid
flowchart TD
    U["User Query"] --> A["Banking Agent - LangGraph"]

    A --> CB["Memory Context Builder"]

    subgraph STM["SHORT-TERM MEMORY"]
        CP["SQLite Checkpointer"]
        SUM["Conversation Summary"]
        RM["Recent Messages"]
        CP --> DB1[("checkpoints.db")]
        SUM --> DB1
        RM --> DB1
    end

    subgraph LTM["LONG-TERM MEMORY"]
        MM["Memory Manager"]
        EX["Memory Extractor"]
        SM["Semantic Memory"]
        EM["Episodic Memory"]
        PM["Procedural Memory"]
        MS["SQLite Memory Store"]
        MM --> SM
        MM --> EM
        MM --> PM
        SM --> MS
        EM --> MS
        PM --> MS
        MS --> DB2[("memory.db")]
    end

    subgraph RET["ADDITIONAL MEMORY RETRIEVAL"]
        KB["Knowledge Base"]
        SR["Summary Retrieval"]
        VS["Vector Store"]
        KB --> VS
        SR --> VS
        VS --> DB2
    end

    CP --> CB
    SUM --> CB
    RM --> CB
    MS --> CB
    VS --> CB

    CB --> CTX["Combined Context"]
    CTX --> SP["Specialist Agent"]
    SP --> LLM["Groq LLM"]
    LLM --> R["Response to User"]

    R --> EX
    EX --> MM
```

## Main Components

| Component | Responsibility |
|---|---|
| SQLite Checkpointer | Persists LangGraph conversation state |
| Conversation Summary | Compresses older conversation messages |
| Recent Messages | Retains recent conversation history |
| Memory Extractor | Extracts candidate long-term memories |
| Memory Manager | Handles memory CRUD operations |
| Semantic Memory | Stores user facts and preferences |
| Episodic Memory | Stores past interaction information |
| Procedural Memory | Stores reusable procedures |
| Knowledge Base | Stores reusable domain knowledge |
| Vector Store | Supports similarity-based retrieval |

## Storage

| Database | Contents |
|---|---|
| `checkpoints.db` | Conversation state, summary and recent messages |
| `memory.db` | Long-term memories, knowledge and summary vector stores |

## Key Features

- Short-term and long-term memory.
- Persistent conversation state using LangGraph.
- Automatic conversation summarization.
- Long-term memory extraction and retrieval.
- Memory CRUD: Create, Read, Update and Delete.
- User-level memory isolation.
- SQLite-based persistent storage.