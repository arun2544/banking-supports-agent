from langchain.tools import tool, ToolRuntime
from sqlalchemy import select

from app.database.db import SessionLocal
from app.database.models import Customer
from app.agents.context import BankingContext


# --------------------------------------------------
# FAQ KNOWLEDGE BASE
# --------------------------------------------------

FAQS = {
    "minimum_balance": {
        "keywords": [
            "minimum balance",
            "maintain balance",
            "balance requirement",
            "minimum amount",
        ],
        "answer": (
            "Minimum balance requirements depend on your account type "
            "and the bank's rules. Please check your bank's official "
            "website or account terms for the exact requirement."
        ),
    },

    "statement": {
        "keywords": [
            "statement",
            "bank statement",
            "account statement",
            "transaction statement",
        ],
        "answer": (
            "You can generally download or request your account statement "
            "through your bank's official mobile app, internet banking, "
            "or branch."
        ),
    },

    "lost_card": {
        "keywords": [
            "lost card",
            "stolen card",
            "missing card",
            "block card",
            "blocked card",
            "card stolen",
            "debit card lost",
            "credit card lost",
        ],
        "answer": (
            "If your card is lost or stolen, immediately use your bank's "
            "official app or contact the bank through its official phone "
            "number to block the card. Never share your PIN, OTP, or CVV."
        ),
    },

    "working_hours": {
        "keywords": [
            "working hours",
            "support hours",
            "customer service hours",
            "bank hours",
            "opening hours",
            "when is support available",
        ],
        "answer": (
            "The support hours for this demo bank have not been configured. "
            "Please check your bank's official website or contact its "
            "official customer support."
        ),
    },

    "otp_security": {
        "keywords": [
            "otp",
            "one time password",
            "verification code",
            "otp fraud",
        ],
        "answer": (
            "Never share your OTP with anyone. Bank employees should not "
            "ask you to disclose your OTP, PIN, password, or CVV. "
            "Only enter OTPs on trusted official banking pages or apps "
            "when you initiated the transaction."
        ),
    },

    "failed_transaction": {
        "keywords": [
            "failed transaction",
            "transaction failed",
            "payment failed",
            "failed payment",
            "money deducted",
            "amount deducted",
            "debited but",
            "debit but",
        ],
        "answer": (
            "If a transaction failed but money was deducted, check your "
            "transaction history and save the transaction reference. "
            "Contact your bank through its official support channel to "
            "report the issue. Reversal timelines depend on the bank "
            "and transaction type."
        ),
    },

    "refund": {
        "keywords": [
            "refund",
            "money back",
            "return payment",
            "refund status",
            "refund delayed",
        ],
        "answer": (
            "For a refund, check the transaction status and the merchant's "
            "refund confirmation. If the refund is delayed, contact the "
            "merchant or your bank using official support channels. "
            "Refund timelines depend on the transaction and provider."
        ),
    },

    "atm_cash": {
        "keywords": [
            "atm",
            "cash not dispensed",
            "cash not received",
            "atm withdrawal failed",
            "cash withdrawal",
            "atm money",
        ],
        "answer": (
            "If an ATM did not dispense cash but your account was debited, "
            "record the ATM location, date, time, and transaction reference. "
            "Report the issue to your bank through its official support "
            "channel. Reversal timelines depend on the bank and transaction."
        ),
    },

    "fraud": {
        "keywords": [
            "fraud",
            "scam",
            "phishing",
            "unauthorized transaction",
            "unauthorised transaction",
            "unknown transaction",
            "money stolen",
            "suspicious transaction",
        ],
        "answer": (
            "If you suspect fraud or an unauthorized transaction, contact "
            "your bank immediately through its official channel, secure "
            "your banking credentials, and block affected cards if needed. "
            "Never share OTPs, PINs, passwords, or CVVs."
        ),
    },

    "contact_support": {
        "keywords": [
            "contact support",
            "customer care",
            "customer support",
            "bank helpline",
            "contact bank",
            "phone number",
            "helpline number",
        ],
        "answer": (
            "The contact number for this demo bank has not been configured. "
            "Please use the official contact details on your bank's website "
            "or mobile application."
        ),
    },
}


# --------------------------------------------------
# DEMO BANKING POLICIES
# --------------------------------------------------

POLICIES = {
    "transfer": (
        "This demo assistant cannot execute transfers."
    ),

    "payment": (
        "This demo assistant cannot make payments."
    ),

    "withdrawal": (
        "This demo assistant cannot execute withdrawals."
    ),

    "security": (
        "Never share your PIN, OTP, password, or CVV with anyone."
    ),

    "account": (
        "This demo assistant cannot modify bank accounts."
    ),
}


# --------------------------------------------------
# CUSTOMER INFORMATION TOOL
# --------------------------------------------------

@tool
def get_customer_info(runtime: ToolRuntime[BankingContext]) -> dict:
    """Get the authenticated customer's own profile information."""

    user_id = runtime.context.user_id

    with SessionLocal() as db:
        customer = db.scalar(
            select(Customer).where(
                Customer.user_id == user_id
            )
        )

        if not customer:
            return {"error": "Customer not found"}

        return {
            "user_id": customer.user_id,
            "name": customer.name,
        }


# --------------------------------------------------
# FAQ SEARCH TOOL
# --------------------------------------------------

@tool
def search_faq(question: str) -> str:
    """Search the banking FAQ knowledge base for customer questions."""

    text = question.lower()

    # Find the FAQ topic with the most matching keywords
    best_topic = None
    best_score = 0

    for topic, faq in FAQS.items():
        score = 0

        for keyword in faq["keywords"]:
            if keyword in text:
                score += 1

        if score > best_score:
            best_score = score
            best_topic = topic

    # Return the most relevant matching FAQ
    if best_topic:
        return FAQS[best_topic]["answer"]

    return (
        "No matching FAQ was found in the demo knowledge base. "
        "Please contact your bank through its official support channel."
    )


# --------------------------------------------------
# BANKING POLICY TOOL
# --------------------------------------------------

@tool
def get_banking_policy(topic: str) -> str:
    """Look up a demo banking policy for a topic."""

    text = topic.lower()

    for key, answer in POLICIES.items():
        if key in text:
            return answer

    return (
        "No demo policy was found for this topic. "
        "Please consult your bank's official support."
    )
