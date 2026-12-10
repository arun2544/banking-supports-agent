# Banking Multi-Agent AI Assistant

A read-only banking support chatbot built using **LangGraph, LangChain, Groq, FastAPI, and SQLite**. It uses specialized AI agents to answer account, transaction, and customer support queries securely.

## Architecture Diagram

```mermaid
flowchart TD
    A["User"] --> B["FastAPI + JWT"]
    B --> C["LangGraph Workflow"]

    C <--> D["Memory"]
    C --> E["Security Guards"]
    E --> F["Supervisor Agent"]

    F --> G["Accounts Agent"]
    F --> H["Transactions Agent"]
    F --> I["Support Agent"]

    G --> J[("SQLite Database")]
    H --> J
    I --> J

    G --> C
    H --> C
    I --> C

    C --> K["Final Response"]
    K --> A
```

## Key Features

- **Multi-Agent Architecture:** Separate agents for accounts, transactions, and customer support.
- **Supervisor Routing:** Routes user queries to the appropriate specialist agent.
- **Memory:** Maintains conversation context across messages within a session.
- **Read-Only Security:** Blocks transfers, withdrawals, deposits, and account modifications.
- **JWT Authentication:** Protects API access.
- **Customer Data Isolation:** Prevents access to other customers' banking information.
- **Agent Evaluation:** Includes automated tests and evaluation scripts.

## Tech Stack

| Component | Technology |
|---|---|
| Programming Language | Python |
| Agent Framework | LangChain, LangGraph |
| LLM | Groq – GPT-OSS |
| Backend | FastAPI |
| Database | SQLite, SQLAlchemy |
| Authentication | JWT |
| Memory | Session-based conversation memory |
| Frontend | HTML, CSS, JavaScript |
| Testing | Pytest |

## Project Structure

```text
banking-supports-agent/
│
├── agent/             # Specialized agents and LangGraph workflow
│   ├── accounts_agent.py
│   ├── transactions_agent.py
│   ├── support_agent.py
│   ├── supervisor.py
│   ├── graph.py
│   ├── state.py
│   └── context.py
│
├── backend/           # FastAPI routes, authentication, schemas
│   ├── main.py
│   ├── routes.py
│   ├── auth.py
│   └── schemas.py
│
├── core/              # Configuration and LLM setup
│   ├── config.py
│   └── llm.py
│
├── database/          # Database connection, models, seed data
│   ├── db.py
│   ├── models.py
│   └── seed.py
│
├── memory/            # Conversation memory
│   └── short_term.py
│
├── tools/             # Banking tools
│   ├── accounts_tools.py
│   ├── transactions_tools.py
│   └── customer_tools.py
│
├── frontend/          # Web chat interface
│   ├── index.html
│   ├── script.js
│   └── style.css
│
├── evals/             # Agent evaluation scripts
├── tests/             # Automated tests
│
├── .env.example       # Environment variables template
├── .gitignore
├── requirements.txt
├── pytest.ini
└── README.md
```

## Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/arun2544/banking-supports-agent.git
cd banking-supports-agent
```

### 2. Create a virtual environment

```powershell
python -m venv .venv
```

### 3. Activate the environment (Windows PowerShell)

```powershell
.\.venv\Scripts\Activate.ps1
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

### 5. Configure environment variables

Create your `.env` file from the example:

```powershell
Copy-Item .env.example .env
```

Add your Groq API key and a secure JWT secret to `.env`:

```env
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-20b
DATABASE_URL=sqlite:///./banking.db
JWT_SECRET=your_secure_secret
```

Keep `.env` private. Never upload your API key or other secrets to GitHub.

## Run the Application

Start the FastAPI server from the project root:

```powershell
python -m uvicorn backend.main:app --reload --port 8001
```

Open the application:

- **Web Interface:** http://127.0.0.1:8001/
- **API Documentation:** http://127.0.0.1:8001/docs
- **Health Check:** http://127.0.0.1:8001/health

## Run Tests and Evaluations

Run automated tests:

```bash
python -m pytest -q
```

Run agent evaluations:

```bash
python -m evals.run_evals
```

## Security and Limitations

- Supports read-only banking operations.
- Blocks financial transactions and account modifications.
- Uses JWT authentication and customer-level data isolation.
- Uses synthetic banking data for demonstration.
- Does not connect to real banking systems or process actual financial transactions.

**Disclaimer:** This is an educational demonstration project, not a real banking application.
