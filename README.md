

<div align="center">

# 🏦 Banking Multi-Agent AI Assistant

### A secure, read-only banking support system powered by multi-agent AI.

A multi-agent banking assistant built with LangGraph, LangChain, Groq, FastAPI, and SQLite. Specialized agents handle account, transaction, and customer support queries with authentication, memory, and security guardrails.

**Secure access. Specialized agents. Read-only banking operations.**

<p>
  <img src="https://img.shields.io/badge/Python-3.12-blue.svg" alt="Python">
  <img src="https://img.shields.io/badge/LangGraph-Multi--Agent-orange.svg" alt="LangGraph">
  <img src="https://img.shields.io/badge/LangChain-Framework-green.svg" alt="LangChain">
  <img src="https://img.shields.io/badge/Groq-LLM-f55036.svg" alt="Groq">
  <img src="https://img.shields.io/badge/FastAPI-Backend-009688.svg" alt="FastAPI">
  <img src="https://img.shields.io/badge/SQLite-Database-003B57.svg" alt="SQLite">
</p>

</div>

## 🏗️ Architecture

```mermaid
%%{init: {"flowchart": {"nodeSpacing": 20, "rankSpacing": 25, "padding": 5}}}%%
flowchart TB
    U(["User"]) --> API["FastAPI + JWT"]

    API --> W["LangGraph Workflow"]
    W <--> M["Memory"]
    W --> G["Security Guardrails"]
    G --> S["Supervisor Agent"]

    S --> A["Accounts Agent"]
    S --> T["Transactions Agent"]
    S --> C["Support Agent"]

    A --> AT["Accounts Tools"]
    T --> TT["Transaction Tools"]
    C --> CT["Customer Tools"]

    AT --> DB[("SQLite Database")]
    TT --> DB
    CT --> DB

    classDef user fill:#F1F5F9,stroke:#64748B,color:#0F172A
    classDef backend fill:#DBEAFE,stroke:#2563EB,color:#1E3A8A
    classDef security fill:#FEE2E2,stroke:#DC2626,color:#991B1B
    classDef agent fill:#FFEDD5,stroke:#EA5800,color:#9A3412
    classDef memory fill:#DCFCE7,stroke:#16A34A,color:#14532D
    classDef tools fill:#F3E8FF,stroke:#9333EA,color:#581C87
    classDef storage fill:#E5E7EB,stroke:#6B7280,color:#1F2937

    class U user
    class API,W backend
    class G security
    class S,A,T,C agent
    class M memory
    class AT,TT,CT tools
    class DB storage
```

## ✨ Key Features

- **Multi-Agent Architecture:** Specialized agents handle accounts, transactions, and customer support.
- **Supervisor Routing:** Routes queries to the appropriate specialist agent using LangGraph.
- **Short-Term Memory:** Maintains conversation history using user and session IDs.
- **Persistent Memory:** Stores user preferences and relevant past interactions across sessions.
- **JWT Authentication:** Protects API endpoints with token-based authentication.
- **Security Guardrails:** Prevents cross-user data access and unsupported banking operations.
- **Read-Only Banking:** Retrieves account details and transaction history without modifying banking data.
- **Suspicious Transaction Detection:** Identifies potentially suspicious transactions.
- **Tool-Based Interaction:** Uses specialized tools to retrieve banking information from SQLite.
- **REST API:** Provides backend endpoints through FastAPI.

## 🛠️ Tech Stack

| Category | Technologies |
|---|---|
| Language | Python |
| Agent Framework | LangGraph, LangChain |
| LLM | Groq |
| Backend | FastAPI |
| Database | SQLite, SQLAlchemy |
| Memory | SQLite Checkpointer, Persistent Memory |
| Authentication | JWT |
| Frontend | HTML, CSS, JavaScript |
| Testing | Pytest |

## 🚀 Setup and Installation

### 1. Clone the repository

```bash
git clone https://github.com/arun2544/banking-supports-agent.git
cd banking-supports-agent
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Activate on Windows:

```powershell
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file using `.env.example`.

```env
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-20b
DATABASE_URL=sqlite:///./banking.db
JWT_SECRET=your_secure_secret_key
```

Use your own API key and a secure secret key.

### 5. Run the application

```bash
python -m uvicorn backend.main:app --reload --port 8001
```

## 🌐 Application URLs

| Service | URL |
|---|---|
| Frontend | http://127.0.0.1:8001/ |
| API Documentation | http://127.0.0.1:8001/docs |
| Health Check | http://127.0.0.1:8001/health |

## 🧪 Testing

Run the test suite:

```bash
python -m pytest -v
```

Run agent evaluations:

```bash
python -m evals.run_evals
```

## 🔐 Security and Limitations

- Users can access only their own banking information.
- JWT authentication protects API endpoints.
- Banking operations are strictly read-only.
- Transfers, withdrawals, deposits, bill payments, and account modifications are not supported.
- Uses sample banking data for demonstration purposes.

## ⚠️ Disclaimer

This project is an educational demonstration of a multi-agent banking support system. It is not connected to any real banking institution or production banking infrastructure.

---

<div align="center">

**Built to explore secure multi-agent AI systems with persistent memory and guardrails.**

</div>

