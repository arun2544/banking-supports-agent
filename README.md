# Banking Multi-Agent AI Assistant

A read-only banking support chatbot built using **LangGraph, LangChain, Groq, FastAPI, and SQLite**. It uses specialized AI agents to answer account, transaction, and customer support queries securely.

## Architecture Diagram

```mermaid
flowchart TD
    A[User] --> B[FastAPI + JWT]
    B --> C[LangGraph Workflow]
    C --> D[Security Guards]
    D --> E[Supervisor Agent]

    E --> F[Accounts Agent]
    E --> G[Transactions Agent]
    E --> H[Support Agent]

    F --> I[(SQLite Database)]
    G --> I
    H --> I

    I --> J[Final Response]
    J --> A
```

## Key Features

- **Multi-Agent Architecture:** Separate agents for accounts, transactions, and customer support.
- **Supervisor Routing:** Routes user queries to the appropriate agent.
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
├── app/
│   ├── agents/       # Agents and LangGraph workflow
│   ├── backend/      # FastAPI and authentication
│   ├── database/     # Database models and seed data
│   ├── tools/        # Banking tools
│   └── frontend/     # Web chat interface
│
├── evals/            # Agent evaluation
├── tests/            # Automated tests
├── .env.example      # Environment variables template
├── requirements.txt  # Python dependencies
└── README.md
```

## Installation and Setup

**1. Clone the repository**

```bash
git clone https://github.com/arun2544/banking-supports-agent.git
cd banking-supports-agent
```

**2. Create a virtual environment**

```powershell
python -m venv .venv
```

**3. Activate the environment (Windows PowerShell)**

```powershell
.\.venv\Scripts\Activate.ps1
```

**4. Install dependencies**

```bash
pip install -r requirements.txt
```

**5. Configure environment variables**

Create your `.env` file from the example:

```powershell
Copy-Item .env.example .env
```

Add your Groq API key and a secure JWT secret in `.env`.

```env
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-20b
DATABASE_URL=sqlite:///./banking.db
JWT_SECRET=your_secure_secret
```

Keep `.env` private. Never upload your API key to GitHub.

## Run the Application

Start the FastAPI server:

```bash
uvicorn app.backend.main:app --reload
```

Open the application:

- **Web Interface:** http://127.0.0.1:8000/
- **API Documentation:** http://127.0.0.1:8000/docs

- cd "$HOME\Downloads\banking-supports-agent"

- 
.\.venv\Scripts\Activate.ps1


uvicorn app.backend.main:app --port 8001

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

**Disclaimer:** This is an educational demonstration project, not a real banking application. It does not perform actual financial transactions.
