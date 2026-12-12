# 🧠 Banking Agent Memory Architecture

<div align="center">
  <h3>Persistent memory for a secure, multi-user banking AI agent</h3>
  <p>A memory system that enables the banking assistant to remember user preferences, maintain conversation context across sessions, retrieve relevant information, and forget data when requested.</p>
  <p><strong>The agent remembers. The user stays in control.</strong></p>
</div>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.12-blue.svg" alt="Python">
  <img src="https://img.shields.io/badge/LangGraph-Checkpointer-orange.svg" alt="LangGraph">
  <img src="https://img.shields.io/badge/Groq-LLM-f55036.svg" alt="Groq">
  <img src="https://img.shields.io/badge/SQLite-Persistent%20Memory-003B57.svg" alt="SQLite">
  <img src="https://img.shields.io/badge/Memory-CRUD-brightgreen.svg" alt="Memory CRUD">
</p>

## 🏗️ Memory Architecture

```mermaid
flowchart TB
    U(["User Query"]) --> R["Memory Retrieval"]

    R --> STM["Short-Term Memory"]
    R --> LTM["Long-Term Memory"]

    STM --> SH["Conversation History<br/>+ Summary"]
    LTM --> LM["Semantic Memory<br/>+ Episodic Memory"]

    SH --> C["Context Assembly"]
    LM --> C

    C --> A["Banking AI Agent"]
    A --> RESP(["Response"])

    A --> E["Memory Extraction"]
    E --> CRUD["Create · Update · Delete"]
    CRUD --> LTM

    SH --> DB1[("checkpoints.db")]
    LM --> DB2[("memory.db")]

    classDef user fill:#F1F5F9,stroke:#64748B,color:#0F172A
    classDef short fill:#DBEAFE,stroke:#2563EB,color:#1E3A8A
    classDef long fill:#DCFCE7,stroke:#16A34A,color:#14532D
    classDef context fill:#F3E8FF,stroke:#9333EA,color:#581C87
    classDef agent fill:#FFEDD5,stroke:#EA5800,color:#9A3412
    classDef storage fill:#E5E7EB,stroke:#6B7280,color:#1F2937

    class U,RESP user
    class STM,SH short
    class LTM,LM,E,CRUD long
    class R,C context
    class A agent
    class DB1,DB2 storage
```

## ✨ How It Works

- **Short-term memory:** Stores recent conversation history and summaries using LangGraph SQLite Checkpointer.
- **Long-term memory:** Stores semantic preferences and episodic interactions across sessions.
- **Memory retrieval:** Retrieves relevant information and adds it to the agent's context.
- **Memory management:** Supports Create, Read, Update, and Delete operations.
- **User isolation:** Keeps each user's memories separate.

## 💾 Storage

| Database | Responsibility |
|---|---|
| `checkpoints.db` | Conversation history and summaries |
| `memory.db` | Long-term memories, vector stores, and tool logs |

## 🧪 Tested Capabilities

- Create and retrieve user preferences.
- Remember information across sessions.
- Update existing preferences.
- Delete stored preferences on request.
- Prevent cross-user memory access.

## 🛠️ Technology Stack

Python · LangGraph · LangChain · Groq · SQLite · Sentence Transformers · FastAPI

---

<div align="center">
  <strong>Building AI agents with persistent, user-isolated, and controllable memory.</strong>
</div>
