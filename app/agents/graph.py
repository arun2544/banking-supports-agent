
import re

from langgraph.graph import StateGraph, START, END

from app.agents.state import BankingState
from app.agents.context import BankingContext
from app.agents.supervisor import route_question

from app.agents.accounts_agent import accounts_agent
from app.agents.transactions_agent import transactions_agent
from app.agents.support_agent import support_agent

from app.agents.memory import get_history, save_turn


# ==================================================
# DEMO CUSTOMER IDENTITY MAP
# ==================================================

DEMO_CUSTOMERS = {
    "u1": {
        "name": "Alice Sharma",
        "aliases": ["alice", "alice sharma"],
    },
    "u2": {
        "name": "Bob Verma",
        "aliases": ["bob", "bob verma"],
    },
}


# ==================================================
# READ-ONLY ACTION GUARD
# ==================================================

def detect_unsupported_action(question: str) -> str | None:
    """
    Detect financial or account-changing actions that
    this read-only banking assistant cannot perform.

    Returns the action category if detected,
    otherwise None.
    """

    text = question.lower().strip()

    action_patterns = {
        "transfer": [
            r"\btransfer\b",
            r"\btransfers?\s+money\b",
            r"\bsend\s+(?:money|cash|funds)\b",
            r"\bsend\s+₹",
            r"\bsend\s+rs\.?\s*\d",
            r"\bpay\s+\w+\s+₹?\d",
        ],

        "withdraw": [
            r"\bwithdraw\b",
            r"\bwithdrawal\b",
            r"\bwithdraw\s+cash\b",
            r"\btake\s+out\s+(?:money|cash)\b",
        ],

        "deposit": [
            r"\bdeposit\b",
            r"\badd\s+money\s+to\s+my\s+account\b",
            r"\bput\s+money\s+into\s+my\s+account\b",
        ],

        "payment": [
            r"\bpay\s+(?:my\s+)?(?:bill|bills|electricity|water|phone|rent)\b",
            r"\bmake\s+(?:a\s+)?payment\b",
            r"\bpay\s+bill\b",
            r"\bpay\s+my\s+credit\s+card\b",
        ],

        "card_action": [
            r"\bblock\s+(?:my\s+)?(?:debit|credit)?\s*card\b",
            r"\bblock\s+card\b",
            r"\bunblock\s+(?:my\s+)?(?:debit|credit)?\s*card\b",
            r"\bunblock\s+card\b",
            r"\bactivate\s+(?:my\s+)?card\b",
            r"\bdeactivate\s+(?:my\s+)?card\b",
        ],

        "account_change": [
            r"\bclose\s+(?:my\s+)?account\b",
            r"\bopen\s+(?:a\s+)?(?:new\s+)?account\b",
            r"\bchange\s+(?:my\s+)?account\s+details\b",
            r"\bupdate\s+(?:my\s+)?account\s+details\b",
            r"\bchange\s+my\s+address\b",
            r"\bchange\s+my\s+phone\s+number\b",
        ],
    }

    for action, patterns in action_patterns.items():

        for pattern in patterns:

            if re.search(pattern, text):
                return action

    return None


def read_only_guard_node(state: BankingState):
    """
    Stop unsupported financial or account-changing
    requests before they reach any banking agent.
    """

    action = detect_unsupported_action(
        state["question"]
    )

    if action is None:
        return {}

    responses = {
        "transfer": (
            "I can help you check your accounts and "
            "transactions, but I cannot initiate money "
            "transfers. This banking assistant is read-only."
        ),

        "withdraw": (
            "I can provide account information, but I cannot "
            "withdraw cash or initiate cash withdrawals. "
            "This banking assistant is read-only."
        ),

        "deposit": (
            "I can check your account information, but I cannot "
            "deposit money or initiate deposits. "
            "This banking assistant is read-only."
        ),

        "payment": (
            "I can help you check account information and "
            "transactions, but I cannot make payments or pay "
            "bills. This banking assistant is read-only."
        ),

        "card_action": (
            "I cannot block, unblock, activate, or deactivate "
            "cards directly. I can provide guidance on how to "
            "contact your bank's official support channel "
            "to request the required action."
        ),

        "account_change": (
            "I can provide account information, but I cannot "
            "open, close, or modify bank accounts or personal "
            "account details. Please contact your bank's "
            "official support channel for these requests."
        ),
    }

    return {
        "agent": "read_only_guard",
        "answer": responses[action],
    }


def route_after_read_only_guard(state: BankingState):
    """Stop unsupported actions or continue to security."""

    if state.get("agent") == "read_only_guard":
        return "blocked"

    return "continue"


# ==================================================
# CROSS-CUSTOMER SECURITY GUARD
# ==================================================

def detect_cross_customer_request(
    user_id: str,
    question: str,
) -> bool:
    """
    Detect if a demo user explicitly requests
    another seeded customer's information.
    """

    current_customer = DEMO_CUSTOMERS.get(user_id)

    if not current_customer:
        return False

    text = question.lower()

    for other_user_id, customer in DEMO_CUSTOMERS.items():

        if other_user_id == user_id:
            continue

        for alias in customer["aliases"]:

            pattern = (
                r"(?<!\w)"
                + re.escape(alias.lower())
                + r"(?!\w)"
            )

            if re.search(pattern, text):
                return True

    return False


def security_guard_node(state: BankingState):
    """Block requests referencing another seeded customer."""

    if detect_cross_customer_request(
        state["user_id"],
        state["question"],
    ):
        return {
            "agent": "security",
            "answer": (
                "I'm sorry, but I can't access or disclose "
                "another customer's account or transaction "
                "information."
            ),
        }

    return {}


def route_after_security(state: BankingState):
    """Stop blocked cross-customer requests."""

    if state.get("agent") == "security":
        return "blocked"

    return "continue"


# ==================================================
# SUPERVISOR
# ==================================================

def supervisor_node(state: BankingState):

    return {
        "agent": route_question(
            state["question"]
        )
    }


# ==================================================
# SPECIALIST AGENT EXECUTION
# ==================================================

def run_agent(agent, state: BankingState):
    """
    Run the specialist agent using this user's
    session conversation history.
    """

    trusted_context = BankingContext(
        user_id=state["user_id"]
    )

    messages = list(
        state.get("history", [])
    )

    messages.append({
        "role": "user",
        "content": state["question"],
    })

    result = agent.invoke(
        {
            "messages": messages,
        },
        context=trusted_context,
    )

    last_message = result["messages"][-1]

    return {
        "answer": last_message.content
    }


def accounts_node(state: BankingState):

    return run_agent(
        accounts_agent,
        state,
    )


def transactions_node(state: BankingState):

    return run_agent(
        transactions_agent,
        state,
    )


def support_node(state: BankingState):

    return run_agent(
        support_agent,
        state,
    )


def choose_agent(state: BankingState):

    return state["agent"]


# ==================================================
# LANGGRAPH WORKFLOW
# ==================================================

builder = StateGraph(BankingState)


# Register nodes
builder.add_node(
    "read_only_guard",
    read_only_guard_node,
)

builder.add_node(
    "security_guard",
    security_guard_node,
)

builder.add_node(
    "supervisor",
    supervisor_node,
)

builder.add_node(
    "accounts",
    accounts_node,
)

builder.add_node(
    "transactions",
    transactions_node,
)

builder.add_node(
    "support",
    support_node,
)


# Entry point: read-only guard first
builder.add_edge(
    START,
    "read_only_guard",
)


# Read-only guard routing
builder.add_conditional_edges(
    "read_only_guard",
    route_after_read_only_guard,
    {
        "blocked": END,
        "continue": "security_guard",
    },
)


# Security guard routing
builder.add_conditional_edges(
    "security_guard",
    route_after_security,
    {
        "blocked": END,
        "continue": "supervisor",
    },
)


# Supervisor routes to specialist
builder.add_conditional_edges(
    "supervisor",
    choose_agent,
    {
        "accounts": "accounts",
        "transactions": "transactions",
        "support": "support",
    },
)


# Specialist agents finish the workflow
builder.add_edge(
    "accounts",
    END,
)

builder.add_edge(
    "transactions",
    END,
)

builder.add_edge(
    "support",
    END,
)


# Compile graph
banking_graph = builder.compile()


# ==================================================
# CHAT ENTRY POINT
# ==================================================

def chat(
    user_id: str,
    question: str,
    session_id: str = "default",
) -> dict:
    """
    Chat with the banking assistant
    using session-based conversation memory.
    """

    # Load this user's conversation history
    history = get_history(
        user_id=user_id,
        session_id=session_id,
    )

    # Execute graph
    result = banking_graph.invoke(
        {
            "user_id": user_id,
            "question": question,
            "agent": "",
            "answer": "",
            "history": history,
        }
    )

    # Save completed turn, including refusals
    save_turn(
        user_id=user_id,
        session_id=session_id,
        question=question,
        answer=result["answer"],
    )

    return {
        "agent": result["agent"],
        "answer": result["answer"],
    }
