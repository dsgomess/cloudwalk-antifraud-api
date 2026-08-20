from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func, case
from sqlalchemy.exc import IntegrityError

from .database import init_db, get_db, Transaction
from .schemas import TransactionRequest, TransactionResponse, ChargebackUpdate
from .fraud_engine import evaluate


# ── Modern Lifecycle Manager (replaces @app.on_event) ─────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="CloudWalk Anti-Fraud API",
    version="1.0.0",
    description="Real-time transaction risk analysis and anti-fraud decision engine.",
    lifespan=lifespan
)


# ── Monitoring & Health Status Endpoints ──────────────────────────────────────
@app.get("/", tags=["Health"])
def root():
    return {"message": "Anti-Fraud API is running"}


@app.get("/health", tags=["Health"], status_code=status.HTTP_200_OK)
def health():
    return {"status": "ok"}


# ── POST /transactions ─────────────────────────────────────────────────────────
@app.post(
    "/transactions", 
    response_model=TransactionResponse, 
    status_code=status.HTTP_200_OK,
    tags=["Anti-Fraud Engine"]
)
def analyze_transaction(payload: TransactionRequest, db: Session = Depends(get_db)):
    """
    Receives transaction data and returns the recommendation ('approve' or 'deny').

    - Layer 1: Hard rules (previous chargeback history, velocity check, amount limit)
    - Layer 2: Risk score (shared device, nighttime window, shared card)
    """
    # 1. Prior check for idempotency / duplicates
    existing = db.query(Transaction).filter(
        Transaction.transaction_id == payload.transaction_id
    ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, 
            detail="transaction_id already processed"
        )

    # 2. Evaluation in the anti-fraud engine
    result = evaluate(payload, db)

    # 3. Transaction persistence with safe concurrency handling
    new_txn = Transaction(
        transaction_id      = payload.transaction_id,
        user_id             = payload.user_id,
        card_number         = payload.card_number,
        merchant_id         = payload.merchant_id,
        device_id           = payload.device_id,
        transaction_date    = payload.transaction_date,
        transaction_amount  = payload.transaction_amount,
        recommendation      = result["recommendation"],
        has_cbk             = False
    )

    try:
        db.add(new_txn)
        db.commit()
        db.refresh(new_txn)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="transaction_id already processed (concurrent request)"
        )
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database persistence error: {str(e)}"
        )

    return TransactionResponse(
        transaction_id = payload.transaction_id,
        recommendation = result["recommendation"],
        score          = result["score"],
        reasons        = result["reasons"],
    )


# ── PATCH /transactions/{id}/chargeback ───────────────────────────────────────
@app.patch(
    "/transactions/{transaction_id}/chargeback", 
    status_code=status.HTTP_200_OK,
    tags=["Chargebacks"]
)
def update_chargeback(transaction_id: int, body: ChargebackUpdate, db: Session = Depends(get_db)):
    """
    Updates the chargeback status of a transaction after asynchronous notification from the issuer.
    Populates historical data to block future attempts by the cardholder (Rule 3).
    """
    txn = db.query(Transaction).filter(
        Transaction.transaction_id == transaction_id
    ).first()
    
    if not txn:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail="Transaction not found"
        )

    txn.has_cbk = body.has_cbk
    db.commit()
    return {"transaction_id": transaction_id, "has_cbk": body.has_cbk, "status": "updated"}


# ── GET /users/{user_id}/risk ──────────────────────────────────────────────────
@app.get(
    "/users/{user_id}/risk", 
    status_code=status.HTTP_200_OK,
    tags=["Risk Intelligence"]
)
def user_risk(user_id: int, db: Session = Depends(get_db)):
    """
    Returns the user's risk profile by aggregating metrics directly via the database.
    """
    stats = (
        db.query(
            func.count(Transaction.id).label("total"),
            func.sum(case((Transaction.has_cbk == True, 1), else_=0)).label("chargebacks"),
            func.sum(case((Transaction.recommendation == "deny", 1), else_=0)).label("denied")
        )
        .filter(Transaction.user_id == user_id)
        .first()
    )

    if not stats or stats.total == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail="User not found in transaction history"
        )

    total = stats.total
    chargebacks = stats.chargebacks or 0
    denied = stats.denied or 0
    chargeback_rate = round((chargebacks / total) * 100, 1) if total > 0 else 0.0

    return {
        "user_id": user_id,
        "total_transactions": total,
        "chargebacks": chargebacks,
        "denied": denied,
        "chargeback_rate": chargeback_rate
    }