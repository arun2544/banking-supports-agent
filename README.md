# Banking Multi-Agent AI Assistant

A secure, read-only banking support assistant built with **LangGraph, LangChain, Groq, FastAPI, and SQLite**.

The system uses specialized AI agents to answer account, transaction, and customer-support questions. It combines persistent conversation memory, user-scoped long-term memory, JWT authentication, and security guardrails.

## Key Features

- **Multi-Agent Architecture:** Separate agents for accounts, transactions, and customer support.
- **Supervisor Routing:** LangGraph routes user queries to the appropriate specialist.
- **Short-Term Memory:** Maintains conversation history and summaries across a conversation thread.
- **Long-Term Memory:** Stores relevant preferences, significant events, approved procedures, and support knowledge.
- **Memory Extraction:** Extracts and validates useful information from user messages before storing it.
- **Memory Retrieval:** Retrieves relevant memories using user identity and the current query.
- **JWT Authentication:** Protects API access with token-based authentication.
- **Security Guardrails:** Prevents cross-user data access and unsupported banking operations.
- **Read-Only Banking:** Retrieves banking information without changing account data.
- **Suspicious Transaction Detection:** Identifies potentially suspicious transactions.
- **REST API:** Exposes application functionality through FastAPI.

## Architecture

```mermaid
flowchart TB
    U([User]) --> API[FastAPI]
    API --> AUTH[JWT Authentication]
    AUTH --> GRAPH[LangGraph Workflow]

    GRAPH <--> MEM[Memory Layer]
    GRAPH --> GUARD[Security Guardrails]
    GUARD --> SUP[Supervisor Agent]

    SUP --> ACC[Accounts Agent]
    SUP --> TXN[Transactions Agent]
    SUP --> SUPPORT[Support Agent]

    ACC --> TOOLS[Banking Tools]
    TXN --> TOOLS
    SUPPORT --> TOOLS
    TOOLS --> BANKDB[(Banking SQLite Database)]

    subgraph Memory
        STM[Short-Term Memory]
        LTM[Long-Term Memory]
        STM --> CHECKPOINT[(SQLite Checkpointer)]
        LTM --> MEMDB[(Memory SQLite Database)]
    end

    MEM --> STM
    MEM --> LTM
```

## Multi-Agent Workflow

1. The user sends a request through the FastAPI backend.
2. JWT authentication identifies the user.
3. The LangGraph workflow retrieves relevant conversation and long-term memory.
4. Security guardrails validate the request and enforce access restrictions.
5. The supervisor routes the request to a specialist agent.
6. The specialist uses read-only banking tools to retrieve information.
7. The response is returned to the user.
8. Relevant user messages are processed for memory extraction.

### Specialist Agents

| Agent | Responsibility |
|---|---|
| Accounts Agent | Account details and balances |
| Transactions Agent | Transaction history and suspicious transactions |
| Support Agent | Banking support and customer queries |
| Supervisor | Selects the appropriate specialist |

## Memory Architecture

The project uses a separate memory architecture under `memory_core/`, integrated through the `memory/agent_memory.py` facade.

### Memory Types

| Memory Type | Purpose | Example |
|---|---|---|
| Short-Term | Current conversation history and summaries | Recent messages in a conversation |
| Semantic | Stable user preferences | Preferred language or response style |
| Episodic | Significant banking and security events | Lost debit card or suspected fraud |
| Procedural | Approved support procedures | Steps for reporting a lost card |
| Knowledge | Banking support reference information | Lost-card support guidance |

### Memory Processing Flow

```mermaid
flowchart TD
    MSG[User Message] --> EX[Memory Extractor]
    EX --> VALID[Validation and Safety Checks]

    VALID --> SEM[Semantic Memory]
    VALID --> EPI[Episodic Memory]

    SEM --> DB[(Memory SQLite Database)]
    EPI --> DB

    QUERY[Current User Query] --> RET[Memory Retriever]
    DB --> RET

    PROC[Approved Procedures] --> RET
    KB[Knowledge Base] --> RET
    STM[Short-Term Context] --> RET

    RET --> CTX[Retrieved Context]
    CTX --> AGENT[Banking Agent]
```

### Memory Components

```text
memory_core/
├── __init__.py
├── db.py
├── manager.py
├── short_term.py
├── semantic.py
├── episodic.py
├── procedural.py
├── extractor.py
└── retriever.py
```

| Module | Responsibility |
|---|---|
| `db.py` | SQLite database initialization, tables, and transactions |
| `manager.py` | Central interface for memory storage and retrieval operations |
| `short_term.py` | Short-term context support |
| `semantic.py` | User preference storage |
| `episodic.py` | Significant interaction and event storage |
| `procedural.py` | Approved support procedure storage |
| `extractor.py` | Structured extraction and validation of memory candidates |
| `retriever.py` | Retrieves relevant memories and builds context |

### Memory Safety

- Semantic memory uses an explicit allowlist of supported preference fields.
- Sensitive information is filtered before storage.
- Episodic memory is restricted to significant banking and security events.
- Procedural memory writes require approval.
- Memory retrieval is scoped to the authenticated user where applicable.
- Retrieved memories and knowledge are treated as reference data, not system instructions.
- Retrieved memory is not treated as a source of current balances or live transaction facts.
- Extraction logs help prevent duplicate processing of the same message.

### Database Separation

The project keeps banking data, conversation checkpoints, and the new long-term memory database separate.

| Database | Purpose |
|---|---|
| `banking.db` | Banking demonstration data |
| Checkpoint database | LangGraph conversation state |
| `memory_v2.db` | New long-term memory architecture |

The `BANKING_MEMORY_DB_PATH` environment variable configures the long-term memory database. Keeping it separate protects the existing banking and checkpoint data.

## Tech Stack

| Category | Technologies |
|---|---|
| Language | Python |
| Agent Framework | LangGraph, LangChain |
| LLM Provider | Groq |
| LLM Model | `openai/gpt-oss-20b` |
| Backend | FastAPI |
| Database | SQLite |
| Memory | SQLite, LangGraph Checkpointing |
| Authentication | JWT |
| Frontend | HTML, CSS, JavaScript |
| Testing | Pytest |

## Project Structure

```text
banking-supports-agent/
│
├── agent/
│   ├── graph.py
│   ├── accounts_agent.py
│   ├── transactions_agent.py
│   └── support_agent.py
│
├── backend/
│   └── main.py
│
├── memory/
│   ├── agent_memory.py
│   ├── short_term.py
│   └── ...
│
├── memory_core/
│   ├── db.py
│   ├── manager.py
│   ├── short_term.py
│   ├── semantic.py
│   ├── episodic.py
│   ├── procedural.py
│   ├── extractor.py
│   └── retriever.py
│
├── tools/
├── database/
├── core/
├── frontend/
├── evals/
├── tests/
│   └── test_memory_core.py
│
├── .env.example
├── requirements.txt
└── README.md
```

## Setup and Installation

### 1. Clone the repository

```bash
git clone https://github.com/arun2544/banking-supports-agent.git
cd banking-supports-agent
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Activate it on Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file using `.env.example`.

Configure the required values:

```env
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-20b

DATABASE_URL=sqlite:///./banking.db
JWT_SECRET=your_secure_secret_key

BANKING_MEMORY_DB_PATH=memory_v2.db
```

Use your own API key and a strong secret key. Keep `.env` private and never commit it to Git.

### 5. Run the application

```powershell
python -m uvicorn backend.main:app --reload --port 8001
```

## Application URLs

| Service | URL |
|---|---|
| Frontend | http://127.0.0.1:8001/ |
| API Documentation | http://127.0.0.1:8001/docs |
| Health Check | http://127.0.0.1:8001/health |

## Testing

### Run memory architecture tests

```powershell
python -m pytest tests/test_memory_core.py -v
```

### Run the complete test suite

```powershell
python -m pytest -v
```

Some agent and workflow tests make live requests to Groq. They require a valid API key and available API quota.

### Run agent evaluations

```powershell
python -m evals.run_evals
```

## Security and Limitations

- Users can access only their own banking information.
- JWT authentication protects API endpoints.
- Banking operations are strictly read-only.
- Transfers, withdrawals, deposits, bill payments, and account modifications are not supported.
- Memory extraction validates candidate information before storage.
- Sensitive information is filtered from persistent memory.
- Procedural memory is restricted to approved support guidance.
- The application uses sample banking data for demonstration purposes.
- LLM responses may depend on external API availability and quota.

## Future Improvements

- Add more comprehensive automated memory evaluation.
- Improve semantic retrieval with embedding-based similarity.
- Add memory lifecycle policies and retention controls.
- Expand security and adversarial testing.
- Improve observability for memory extraction and retrieval.

---

**Built to explore secure multi-agent AI systems, persistent memory, and banking-specific guardrails.**
