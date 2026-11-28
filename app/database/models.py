from sqlalchemy import String, Float, Boolean, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from app.database.db import Base

class Customer(Base):
    __tablename__ = "customers"
    user_id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String)

class Account(Base):
    __tablename__ = "accounts"
    account_id: Mapped[str] = mapped_column(String, primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("customers.user_id"))
    account_type: Mapped[str] = mapped_column(String)
    balance: Mapped[float] = mapped_column(Float)

class Card(Base):
    __tablename__ = "cards"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("customers.user_id"))
    card_type: Mapped[str] = mapped_column(String)
    credit_limit: Mapped[float] = mapped_column(Float)
    available_limit: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String)

class Transaction(Base):
    __tablename__ = "transactions"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    transaction_id: Mapped[str] = mapped_column(String, unique=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("customers.user_id"))
    merchant: Mapped[str] = mapped_column(String)
    amount: Mapped[float] = mapped_column(Float)
    transaction_type: Mapped[str] = mapped_column(String)
    flagged: Mapped[bool] = mapped_column(Boolean, default=False)
