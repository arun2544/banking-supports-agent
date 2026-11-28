from sqlalchemy import select
from app.database.db import SessionLocal
from app.database.models import Customer, Account, Card, Transaction

def seed_database():
    with SessionLocal() as db:
        # Avoid inserting duplicate demo data if seed runs more than once.
        if db.scalar(select(Customer).where(Customer.user_id == "u1")):
            return

        db.add_all([
            Customer(user_id="u1", name="Alice Sharma"),
            Customer(user_id="u2", name="Bob Verma"),
        ])
        db.add_all([
            Account(account_id="A1", user_id="u1", account_type="Savings", balance=52340),
            Account(account_id="A2", user_id="u1", account_type="Current", balance=18200),
            Account(account_id="A3", user_id="u2", account_type="Savings", balance=24345),
        ])
        db.add_all([
            Card(user_id="u1", card_type="Visa", credit_limit=100000, available_limit=75000, status="Active"),
            Card(user_id="u2", card_type="Mastercard", credit_limit=50000, available_limit=40000, status="Active"),
        ])
        db.add_all([
            Transaction(transaction_id="T1001", user_id="u1", merchant="Amazon", amount=4200, transaction_type="Debit", flagged=False),
            Transaction(transaction_id="T1002", user_id="u1", merchant="Swiggy", amount=650, transaction_type="Debit", flagged=False),
            Transaction(transaction_id="T1003", user_id="u1", merchant="Salary", amount=50000, transaction_type="Credit", flagged=False),
            Transaction(transaction_id="T1004", user_id="u1", merchant="Unknown Merchant", amount=52000, transaction_type="Debit", flagged=True),
            Transaction(transaction_id="T2001", user_id="u2", merchant="Flipkart", amount=1200, transaction_type="Debit", flagged=False),
        ])
        db.commit()
