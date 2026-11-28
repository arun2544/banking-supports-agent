from langchain.tools import tool, ToolRuntime
from sqlalchemy import select

from app.database.db import SessionLocal
from app.database.models import Account, Card
from app.agents.context import BankingContext


@tool
def list_accounts(runtime: ToolRuntime[BankingContext]) -> list:
    """List accounts belonging to the authenticated customer."""
    user_id = runtime.context.user_id

    with SessionLocal() as db:
        rows = db.scalars(
            select(Account).where(Account.user_id == user_id)
        ).all()

        return [
            {
                "account_id": a.account_id,
                "type": a.account_type,
                "balance": a.balance,
            }
            for a in rows
        ]


@tool
def get_balance(
    account_id: str,
    runtime: ToolRuntime[BankingContext],
) -> dict:
    """Get the balance of an account owned by the authenticated customer."""
    user_id = runtime.context.user_id

    with SessionLocal() as db:
        row = db.scalar(
            select(Account).where(
                Account.user_id == user_id,
                Account.account_id == account_id,
            )
        )

        if not row:
            return {"error": "Account not found"}

        return {
            "account_id": row.account_id,
            "type": row.account_type,
            "balance": row.balance,
        }


@tool
def get_card_info(runtime: ToolRuntime[BankingContext]) -> list:
    """Get card information belonging to the authenticated customer."""
    user_id = runtime.context.user_id

    with SessionLocal() as db:
        rows = db.scalars(
            select(Card).where(Card.user_id == user_id)
        ).all()

        return [
            {
                "card_type": c.card_type,
                "credit_limit": c.credit_limit,
                "available_limit": c.available_limit,
                "status": c.status,
            }
            for c in rows
        ]