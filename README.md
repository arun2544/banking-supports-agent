# Banking Multi-Agent AI Assistant

A read-only banking support chatbot built using **LangGraph, LangChain, Groq, FastAPI, and SQLite**. It uses specialized AI agents to securely answer account, transaction, and customer support queries.

## Architecture Diagram

```mermaid
flowchart TB
    subgraph Interface
        A[User] --> B[FastAPI + JWT]
    end

    subgraph Orchestration
        B --> C[LangGraph Workflow]
        C <--> D[Memory]
        C --> E[Security Guardrails]
        E --> F[Supervisor Agent]
    end

    subgraph Agents
        F --> G[Accounts Agent]
        F --> H[Transactions Agent]
        F --> I[Support Agent]
    end

    subgraph Tools
        G --> J[Accounts Tools]
        H --> K[Transactions Tools]
        I --> L[Customer Tools]
    end

    J --> M[(SQLite Database)]
    K --> M
    L --> M
```

## Key Features

- **Multi-Agent Architecture:** Specialized agents handle account, transaction, and customer support queries.
- **Supervisor Routing:** Routes user queries to the appropriate specialist agent.
- **Short-Term Memory:** Maintains conversation history using user and session IDs.
- **JWT Authentication:** Protects API endpoints through token-based authentication.
- **Security Guardrails:** Prevents unauthorized access and unsupported banking operations.
- **Read-Only Operations:** Allows users to check account details and transaction history without modifying banking data.
- **Suspicious Transaction Detection:** Identifies potentially suspicious transactions.
- **Tool-Based Interaction:** Specialized tools retrieve account, transaction, and customer information from SQLite.
- **REST API:** Built with FastAPI.

## Tech Stack

| Category | Technologies |
|---|---|
| Language | Python |
| Agent Framework | LangGraph, LangChain |
| LLM | Groq |
| Backend | FastAPI |
| Database | SQLite, SQLAlchemy |
| Authentication | JWT |
| Frontend | HTML, CSS, JavaScript |
| Testing | Pytest |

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

Activate it on Windows:

```powershell
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file in the project root using `.env.example`.

Configure the required values:

```env
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-20b
DATABASE_URL=sqlite:///./banking.db
SECRET_KEY=your_secret_key
```

Use your own API key and a secure secret key.

### 5. Run the application

```bash
python -m uvicorn backend.main:app --reload --port 8001
```

## Application URLs

| Service | URL |
|---|---|
| Frontend | http://127.0.0.1:8001/ |
| API Documentation | http://127.0.0.1:8001/docs |
| Health Check | http://127.0.0.1:8001/health |

## Running Tests

Run the test suite:

```bash
python -m pytest -v
```

Run evaluations:

```bash
python -m evals.run_evals
```

## Security and Limitations

- Users can access only their own banking information.
- Authentication is handled using JWT.
- Banking operations are read-only.
- Transfers, withdrawals, deposits, bill payments, and account modifications are not supported.
- The application uses sample banking data for demonstration purposes.

## Disclaimer

This project is an educational demonstration of a multi-agent banking support system. It is not connected to any real banking institution or production banking infrastructure.
