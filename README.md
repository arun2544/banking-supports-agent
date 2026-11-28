# Banking Multi-Agent AI Assistant

A read-only banking support assistant built using **LangGraph, LangChain, Groq, FastAPI, and SQLite**. It uses specialized AI agents to handle account queries, transaction questions, and customer support with authentication, customer data isolation, and read-only restrictions.

## Features

- Multi-agent architecture with Accounts, Transactions, and Support agents
- Supervisor-based agent routing
- Read-only guard for financial operations
- JWT authentication
- Customer data isolation
- Session-based conversation memory
- FastAPI backend and web chat interface
- SQLite database with synthetic banking data
- Automated tests and agent evaluation framework

## Architecture

```mermaid
flowchart TD
    A[User] --> B[FastAPI Backend]
    B --> C[JWT Authentication]
    C --> D[LangGraph Workflow]
    D --> E[Read-Only Guard]
    E --> F[Security Guard]
    F --> G[Supervisor]
    G --> H[Accounts Agent]
    G --> I[Transactions Agent]
    G --> J[Support Agent]
    H --> K[Tools / SQLite]
    I --> K
    J --> K
    K --> L[Final Response]
```

## Tech Stack

| Component | Technology |
|---|---|
| Language | Python |
| Agent Framework | LangChain, LangGraph |
| LLM | Groq (`openai/gpt-oss-20b`) |
| Backend | FastAPI |
| Database | SQLite, SQLAlchemy |
| Authentication | JWT |
| Frontend | HTML, CSS, JavaScript |
| Testing | Pytest |

## Project Structure

```text
app/
├── agents/       # Multi-agent workflow and routing
├── backend/      # FastAPI, authentication, routes
├── database/     # SQLite models and seed data
├── tools/        # Agent tools
└── frontend/     # Web chat interface

evals/            # Agent evaluation
tests/            # Automated tests
```

## Setup & Run

```bash
git clone https://github.com/arun2544/banking-supports-agent.git
cd banking-supports-agent

python -m venv .venv
```

Activate the environment (Windows PowerShell):

```powershell
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Configure `.env` using `.env.example` and add your Groq API key and JWT secret.

Start the application:

```bash
uvicorn app.backend.main:app --reload
```

Open: `http://127.0.0.1:8000/`

API docs: `http://127.0.0.1:8000/docs`

## Testing

```bash
python -m pytest -q
python -m evals.run_evals
```

## Security

- Read-only operations only; transfers, withdrawals, deposits, and account modifications are blocked.
- Users cannot access other customers' banking information.
- JWT authentication protects API access.
- Uses synthetic demo data only.

> **Disclaimer:** This is a demonstration project and is not a real banking system. No real financial transactions are performed.
