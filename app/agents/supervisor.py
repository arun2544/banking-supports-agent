import json

from app.llm import get_llm


# Initialize Groq LLM
llm = get_llm()


def route_question(question: str) -> str:
    """
    Hybrid supervisor routing:

    1. Support priority rules
    2. Accounts priority rules
    3. Transactions priority rules
    4. LLM routing for ambiguous questions
    5. Fallback routing
    """

    text = question.lower()

    # --------------------------------------------------
    # 1. SUPPORT PRIORITY ROUTING
    # --------------------------------------------------

    support_keywords = [
        # Lost or stolen cards
        "lost card",
        "lost my card",
        "lost my debit card",
        "lost my credit card",
        "lost debit card",
        "lost credit card",
        "debit card missing",
        "credit card missing",
        "my card is missing",
        "stolen card",
        "card stolen",

        # Card blocking
        "block card",
        "blocked card",
        "block my card",
        "how do i block",
        "how to block",

        # ATM problems
        "atm did not dispense",
        "cash not dispensed",
        "cash not received",
        "atm withdrawal failed",
        "atm problem",
        "atm issue",

        # Failed payments
        "failed transaction",
        "transaction failed",
        "payment failed",
        "money deducted",
        "amount deducted",
        "debited but",
        "debit but",

        # Refunds
        "refund",
        "money back",
        "refund status",
        "refund delayed",

        # Fraud and security
        "unauthorized transaction",
        "unauthorised transaction",
        "unauthorized",
        "unauthorised",
        "fraud",
        "scam",
        "phishing",
        "otp",
        "one time password",
        "pin",
        "forgot password",

        # Customer support
        "customer support",
        "customer care",
        "contact support",
        "bank helpline",
        "working hours",
        "support hours",
        "bank policies",
        "minimum balance",
        "bank charges",
        "bank fees",
    ]

    if any(keyword in text for keyword in support_keywords):
        return "support"

    # --------------------------------------------------
    # 2. ACCOUNTS PRIORITY ROUTING
    # --------------------------------------------------

    account_keywords = [
        "account balance",
        "my balance",
        "available balance",
        "show my accounts",
        "list my accounts",
        "account details",
        "savings account",
        "current account",
        "credit card limit",
        "credit card details",
        "card limit",
        "available credit",
        "credit limit",
        "how much money",
        "how much do i have",
    ]

    if any(keyword in text for keyword in account_keywords):
        return "accounts"

    # --------------------------------------------------
    # 3. TRANSACTIONS PRIORITY ROUTING
    # --------------------------------------------------

    transaction_keywords = [
        "transaction",
        "transactions",
        "transaction history",
        "recent transactions",
        "merchant",
        "amazon",
        "swiggy",
        "flipkart",
        "spending",
        "spent",
        "debit",
        "flagged",
        "suspicious transaction",
        "transaction search",
        "purchase",
        "purchases",
        "expense",
        "expenses",
        "payment history",
    ]

    if any(keyword in text for keyword in transaction_keywords):
        return "transactions"

    # --------------------------------------------------
    # 4. LLM ROUTING FOR AMBIGUOUS QUESTIONS
    # --------------------------------------------------

    prompt = f"""
You are a supervisor for a banking customer support system.

Choose the best agent for the user's question.

Available agents:

1. accounts
   - Account balance
   - Account list
   - Savings and current accounts
   - Credit card details and limits
   - Account information

2. transactions
   - Recent transactions
   - Transaction history
   - Merchant searches
   - Spending analysis
   - Transaction investigation

3. support
   - Banking FAQs
   - Lost or stolen cards
   - Card blocking
   - ATM problems
   - Failed payments
   - Refunds
   - Fraud and security
   - OTP and PIN safety
   - Banking policies
   - General customer support

Rules:
- Select exactly one agent.
- Understand the user's intent, not only keywords.
- Account balance and account information -> accounts.
- Transaction history, merchant searches, and spending -> transactions.
- Card problems, ATM problems, refunds, security, and general banking
  questions -> support.

Return ONLY valid JSON in this format:
{{"agent": "support"}}

The agent must be exactly one of:
accounts, transactions, support

User question:
{question}
"""

    response = llm.invoke(prompt)

    content = response.content

    # Handle text or content-block responses
    if isinstance(content, str):
        content = content.strip()

    elif isinstance(content, list):
        content = "".join(
            block.get("text", "")
            for block in content
            if isinstance(block, dict)
        ).strip()

    else:
        content = ""

    # --------------------------------------------------
    # 5. PARSE LLM RESPONSE
    # --------------------------------------------------

    try:
        decision = json.loads(content)

        agent = decision.get("agent", "").lower().strip()

        if agent in ["accounts", "transactions", "support"]:
            return agent

    except (json.JSONDecodeError, AttributeError, TypeError):
        pass

    # --------------------------------------------------
    # 6. FALLBACK ROUTING
    # --------------------------------------------------

    # Support fallback
    if any(keyword in text for keyword in support_keywords):
        return "support"

    # Accounts fallback
    if any(keyword in text for keyword in account_keywords):
        return "accounts"

    # Transactions fallback
    if any(keyword in text for keyword in transaction_keywords):
        return "transactions"

    # Default to Support Agent
    return "support"