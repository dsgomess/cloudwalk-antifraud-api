import os
from datetime import datetime, timezone
from sqlalchemy import (
    create_engine, 
    Column, 
    Integer, 
    String, 
    Numeric, 
    Boolean, 
    DateTime, 
    Index,
    func
)
from sqlalchemy.orm import declarative_base, sessionmaker

# ── 12-Factor Setup (supports local SQLite and PostgreSQL in a container) ──
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./antifraud.db")

# Thread adjustment just for SQLite
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(
    DATABASE_URL, 
    connect_args=connect_args,
    pool_pre_ping=True  # Validates active connections before running queries
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# ── Transactional Data Model ─────────────────────────────────────────────
class Transaction(Base):
    """
    Transactional history for validating anti-fraud rules, speed checks, and asynchronous chargeback logging.
    """
    __tablename__ = "transactions"

    id                 = Column(Integer, primary_key=True)
    transaction_id     = Column(Integer, unique=True, nullable=False, index=True)
    user_id            = Column(Integer, nullable=False, index=True)
    card_number        = Column(String(20), nullable=False, index=True)
    merchant_id        = Column(Integer, nullable=False, index=True)
    device_id          = Column(Integer, nullable=True, index=True)
    transaction_date   = Column(DateTime(timezone=True), nullable=False, index=True)
    transaction_amount = Column(Numeric(10, 2), nullable=False)
    recommendation     = Column(String(10), nullable=False)  # "approve" | "deny"
    has_cbk            = Column(Boolean, default=False, nullable=False, index=True)
    created_at         = Column(DateTime(timezone=True), server_default=func.now())

    # ── Composite Indexes for Low Latency (Velocity & Score)─────────────
    __table_args__ = (
        Index("idx_user_txn_date", "user_id", "transaction_date"),
        Index("idx_user_cbk_date", "user_id", "has_cbk", "transaction_date"),
        Index("idx_card_user_date", "card_number", "user_id", "transaction_date"),
        Index("idx_device_user_date", "device_id", "user_id", "transaction_date"),
    )


# ── Session Dependency Injection ─────────────────────────────────────────
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ── Schema Initialization ──────────────────────────────────────────────────
def init_db():
    Base.metadata.create_all(bind=engine)