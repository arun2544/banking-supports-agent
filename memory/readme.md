# 🧠 Banking Agent Memory Architecture

<div align="center">
  <h3>Persistent memory for a secure, multi-user banking AI agent</h3>
  <p>A memory system that enables the banking assistant to remember user preferences, retain conversation context across sessions, retrieve relevant information, and forget data when requested.</p>
  <p><strong>Remember. Retrieve. Update. Forget.</strong></p>
</div>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.12-blue.svg" alt="Python">
  <img src="https://img.shields.io/badge/LangGraph-Checkpointer-orange.svg" alt="LangGraph">
  <img src="https://img.shields.io/badge/SQLite-Persistent%20Storage-003B57.svg" alt="SQLite">
  <img src="https://img.shields.io/badge/Groq-LLM-f55036.svg" alt="Groq">
  <img src="https://img.shields.io/badge/Memory-CRUD-brightgreen.svg" alt="Memory CRUD">
</p>

## 🏗️ Memory Architecture

```mermaid
flowchart TD
    A["User Query"] --> B["Memory Context Builder"]

    B --> C["Short-Term Memory"]
    B --> D["Long-Term Memory"]

    C --> E["Conversation History + Summary"]
    D --> F["Semantic + Episodic Memories"]
    D --> G["Knowledge Retrieval"]

    E --> H["Context Assembly"]
    F --> H
    G --> H

    H --> I["Banking AI Agent"]
    I --> J["Response"]
    J --> K["Memory Extraction"]
    K --> L["Create / Update / Delete"]
    L --> D

    E --> M[("checkpoints.db")]
    F --> N[("memory.db")]
    G --> N

    classDef short fill:#DBEAFE,stroke:#2563EB,color:#1E3A8A
    classDef long fill:#DCFCE7,stroke:#16A34A,color:#14532D
    classDef retrieval fill:#F3E8FF,stroke:#9333EA,color:#581C87
    classDef storage fill:#E5E7EB,stroke:#6B7280,color:#1F2937
    classDef agent fill:#FFEDD5,stroke:#EA5800,color:#9A3412

    class C,E short
    class D,F,G,K,L long
    class B,H retrieval
    class M,N storage
    class I,J agent
```

## 📌 Memory Design

| Layer | Responsibility | Storage |
|---|---|---|
| Short-term memory | Recent messages and conversation summaries | `checkpoints.db` |
| Long-term memory | User preferences and past interactions | `memory.db` |
| Knowledge retrieval | Retrieves relevant stored information | `memory.db` |
| Memory manager | Create, read, update and delete memories | `memory.db` |

## ✨ Key Capabilities

- **Cross-session memory:** Remembers user preferences across new conversations.
- **Conversation summarization:** Preserves important context while managing conversation history.
- **Semantic and episodic memory:** Stores user facts and relevant past interactions.
- **Memory CRUD:** Supports creating, retrieving, updating, and deleting memories.
- **User isolation:** Prevents one user's memories from appearing in another user's context.
- **Explicit forgetting:** Respects user requests to forget stored information.

## 🧪 Tested Capabilities

- Create and retrieve a user preference.
- Retrieve memories in a new session.
- Update an existing preference.
- Delete a stored preference.
- Verify deleted information is no longer retrieved.
- Verify isolation between different users.

## 🛠️ Technology Stack

Python · LangGraph · LangChain · Groq · SQLite · Sentence Transformers · FastAPI

---

<div align="center">
  <strong>Persistent, user-isolated, and controllable memory for AI agents.</strong>
</div>
