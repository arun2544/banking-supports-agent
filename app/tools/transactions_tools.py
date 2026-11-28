import json

from langchain.tools import tool, ToolRuntime
from sqlalchemy import select

from app.database.db import SessionLocal
from app.database.models import Transaction
from app.agents.context import BankingContext


def format_transactions(records: list, empty_message: str) -> str:
    """Convert transaction records into a non-empty string for the LLM."""
    if not records:
        return empty_message

    return json.dumps(records, ensure_ascii=False, indent=2)


@tool
def get_recent_transactions(
    runtime: ToolRuntime[BankingContext],
) -> str:
    """Return recent transactions belonging to the authenticated customer."""

    user_id = runtime.context.user_id

    with SessionLocal() as db:
        rows = db.scalars(
            select(Transaction)
            .where(Transaction.user_id == user_id)
            .order_by(Transaction.id.desc())
            .limit(10)
        ).all()

        records = [
            {
                "transaction_id": t.transaction_id,
                "merchant": t.merchant,
                "amount": t.amount,
                "transaction_type": t.transaction_type,
                "flagged": t.flagged,
            }
            for t in rows
        ]

        return format_transactions(
            records,
            "No recent transactions were found for this customer.",
        )


@tool
def search_transactions(
    keyword: str,
    runtime: ToolRuntime[BankingContext],
) -> str:
    """Search the authenticated customer's transactions by merchant or ID."""

    user_id = runtime.context.user_id

    with SessionLocal() as db:
        rows = db.scalars(
            select(Transaction).where(
                Transaction.user_id == user_id
            )
        ).all()

        key = keyword.lower().strip()

        matches = [
            t for t in rows
            if key in t.merchant.lower()
            or key in t.transaction_id.lower()
        ]

        records = [
            {
                "transaction_id": t.transaction_id,
                "merchant": t.merchant,
                "amount": t.amount,
                "transaction_type": t.transaction_type,
                "flagged": t.flagged,
            }
            for t in matches
        ]

        return format_transactions(
            records,
            f"No transactions matched the search '{keyword}'.",
        )


@tool
def get_flagged_transactions(
    runtime: ToolRuntime[BankingContext],
) -> str:
    """Return flagged transactions belonging to the authenticated customer."""

    user_id = runtime.context.user_id

    with SessionLocal() as db:
        rows = db.scalars(
            select(Transaction).where(
                Transaction.user_id == user_id,
                Transaction.flagged.is_(True),
            )
        ).all()

        records = [
            {
                "transaction_id": t.transaction_id,
                "merchant": t.merchant,
                "amount": t.amount,
                "transaction_type": t.transaction_type,
                "flagged": t.flagged,
            }
            for t in rows
        ]

        return format_transactions(
            records,
            "No flagged transactions were found for this customer.",
        )