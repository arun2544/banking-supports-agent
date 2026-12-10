# Banking Multi-Agent AI Assistant

A read-only banking support chatbot built using **LangGraph, LangChain, Groq, FastAPI, and SQLite**. It uses specialized AI agents to answer account, transaction, and customer support queries securely.

## Architecture Diagram

```mermaid
flowchart TD
    A["User"] --> B["FastAPI + JWT"]
    B --> C["LangGraph Workflow"]
    C --> D["Security Guards"]
    D --> E["Supervisor Agent"]

    E --> F["Accounts Agent"]
    E --> G["Transactions Agent"]
    E --> H["Support Agent"]

    F --> I[("SQLite Database")]
    G --> I
    H --> I

    I --> J["LangGraph Workflow"]
    J --> K["Final Response"]
    K --> A
```

## Key Features

- **Multi-Agent Architecture:** Separate agents for accounts, transactions, and customer support.
- **Supervisor Routing:** Routes user queries to the appropriate specialist agent.
- **Read-Only Security:** Blocks transfers, withdrawals, deposits, and account modifications.
- **JWT Authentication:** Protects API access.
- **Customer Data Isolation:** Prevents access to other customers' banking information.
- **Conversation Memory:** Maintains session-based chat context.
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
| Frontend | HTML, CSS, JavaScript |
| Testing | Pytest |

## Project Structure

```text
banking-supports-agent/
│
├── agent/             # Specialized agents and LangGraph workflow
├── backend/           # FastAPI routes, authentication, schemas
├── core/              # Configuration and LLM setup
├── database/          # Database connection, models, seed data
├── memory/            # Short-term conversation memory
├── tools/             # Banking tools
├── frontend/          # Web chat interface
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

Keep `.env
