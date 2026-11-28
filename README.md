\# Banking Multi-Agent AI Assistant



A read-only banking support assistant built using \*\*LangGraph, LangChain, Groq, FastAPI, and SQLite\*\*. The application uses specialized AI agents to handle account queries, transaction-related questions, and customer support while enforcing authentication, customer data isolation, and read-only restrictions.



\## Features



\- \*\*Multi-agent architecture\*\* — specialized agents for accounts, transactions, and customer support

\- \*\*Supervisor routing\*\* — routes incoming questions to the appropriate agent

\- \*\*Read-only guard\*\* — blocks financial actions such as transfers, withdrawals, deposits, bill payments, and account/card modifications

\- \*\*Security guard\*\* — prevents access to other customers' information

\- \*\*JWT authentication\*\* — authenticated API access

\- \*\*Session memory\*\* — maintains conversational context within a session

\- \*\*SQLite database\*\* — stores demo banking data

\- \*\*FastAPI backend\*\* — API endpoints and interactive API documentation

\- \*\*Web chat interface\*\* — login, new chat, session handling, and chat UI

\- \*\*Automated tests\*\* — validates routing, agents, tools, workflow, API, security, and read-only behavior



\## Architecture



```text

&#x20;                   User

&#x20;                    |

&#x20;                    v

&#x20;             FastAPI Backend

&#x20;                    |

&#x20;              Authentication

&#x20;                    |

&#x20;                    v

&#x20;            LangGraph Workflow

&#x20;                    |

&#x20;                    v

&#x20;            Read-Only Guard

&#x20;                    |

&#x20;                    v

&#x20;              Security Guard

&#x20;                    |

&#x20;                    v

&#x20;               Supervisor

&#x20;                    |

&#x20;        +-----------+-----------+

&#x20;        |           |           |

&#x20;        v           v           v

&#x20;    Accounts    Transactions   Support

&#x20;     Agent        Agent        Agent

&#x20;        |           |           |

&#x20;        +-----------+-----------+

&#x20;                    |

&#x20;                    v

&#x20;            SQLite / Tools

&#x20;                    |

&#x20;                    v

&#x20;              Final Answer

```



\## Specialized Agents



\### 1. Accounts Agent

Handles queries related to:

\- Account balances

\- Account information

\- Credit card details

\- Available credit information



\### 2. Transactions Agent

Handles queries related to:

\- Recent transactions

\- Transaction search

\- Flagged transactions

\- Transaction summaries



\### 3. Customer Support Agent

Handles general banking support queries such as:

\- Banking FAQs

\- Support information

\- General service-related questions



\### 4. Supervisor

Determines which specialist agent should handle the user's question.



\## Security \& Safety



This project is designed as a read-only banking assistant.



\### Read-only restrictions



The assistant does not initiate or execute:



\- Money transfers

\- Withdrawals

\- Deposits

\- Bill payments

\- Card blocking or unblocking

\- Account closure

\- Account detail modifications



Unsupported requests are intercepted by the read-only guard before they reach the specialist agents.



\### Customer data isolation



The security guard prevents users from accessing another customer's banking information.



\### Authentication



The backend uses JWT-based authentication to protect API access.



\### Session memory



Conversation memory is maintained per user and session. Session context is used to support follow-up questions while keeping customer sessions separate.



> This is a demo project using synthetic banking data. It is not a real banking system and must not be used with real financial or customer data.



\## Tech Stack



| Component | Technology |

|---|---|

| Language | Python |

| Agent framework | LangChain |

| Workflow orchestration | LangGraph |

| LLM provider | Groq |

| Model | `openai/gpt-oss-20b` (configurable) |

| Backend | FastAPI |

| Database | SQLite |

| ORM | SQLAlchemy |

| Authentication | JWT |

| Frontend | HTML, CSS, JavaScript |

| Testing | Pytest |



\## Project Structure



```text

banking-agent/

│

├── app/

│   ├── agents/

│   │   ├── accounts\_agent.py

│   │   ├── transactions\_agent.py

│   │   ├── support\_agent.py

│   │   ├── supervisor.py

│   │   ├── graph.py

│   │   ├── memory.py

│   │   ├── context.py

│   │   └── state.py

│   │

│   ├── backend/

│   │   ├── main.py

│   │   ├── routes.py

│   │   ├── auth.py

│   │   └── schemas.py

│   │

│   ├── database/

│   │   ├── db.py

│   │   ├── models.py

│   │   └── seed.py

│   │

│   ├── tools/

│   │   ├── accounts\_tools.py

│   │   ├── transactions\_tools.py

│   │   └── customer\_tools.py

│   │

│   ├── frontend/

│   │   ├── index.html

│   │   ├── script.js

│   │   └── style.css

│   │

│   ├── config.py

│   └── llm.py

│

├── evals/

├── tests/

├── .env.example

├── .gitignore

├── requirements.txt

├── pytest.ini

└── README.md

```



\## Setup



\### 1. Clone the repository



```bash

git clone https://github.com/arun2544/banking-supports-agent.git

cd banking-supports-agent

```



\### 2. Create a virtual environment



Windows PowerShell:



```powershell

python -m venv .venv

.\\.venv\\Scripts\\Activate.ps1

```



\### 3. Install dependencies



```powershell

pip install -r requirements.txt

```



\### 4. Configure environment variables



Copy the example environment file:



```powershell

Copy-Item .env.example .env

```



Update `.env` with your own Groq API key:



```env

GROQ\_API\_KEY=your\_groq\_api\_key

GROQ\_MODEL=openai/gpt-oss-20b

DATABASE\_URL=sqlite:///./banking.db

```



Never commit your `.env` file or API keys.



\## Run the Application



Start the FastAPI server:



```powershell

uvicorn app.backend.main:app --reload

```



Open the web application in your browser:



http://127.0.0.1:8000/



\### API Documentation



FastAPI Swagger documentation:



http://127.0.0.1:8000/docs



\## API Endpoints



| Endpoint | Method | Purpose |

|---|---|---|

| `/login` | POST | Authenticate and obtain a token |

| `/chat` | POST | Send a message to the banking assistant |

| `/healthz` | GET | Health check |

| `/metrics` | GET | Application

