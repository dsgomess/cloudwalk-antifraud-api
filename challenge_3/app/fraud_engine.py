from datetime import datetime, timedelta
from sqlalchemy import func
from sqlalchemy.orm import Session
from .database import Transaction

# ── Thresholds calibrated via EDA ──────────────────────────────────────────
AMOUNT_LIMIT              = 2775.0   # p95 of dataset values (single transaction)
VELOCITY_WINDOW_MIN       = 5        # 5-minute window for transaction count velocity
VELOCITY_MAX_TXN          = 3        # Maximum of 3 transactions within the window
ACCUMULATED_AMOUNT_LIMIT  = 5000.0   # ceiling for SUM(amount) within the window below
ACCUMULATED_WINDOW_MIN    = 10       # time window for accumulated amount check
SCORE_DENY_THRESHOLD      = 70       # Score >= 70 → deny

HIGH_RISK_HOURS = set(range(22, 24)) | set(range(0, 5))  # 10 PM to 4 AM


# ══════════════════════════════════════════════════════════════════════════════
# LAYER 1 — Hard Rules (Immediate Denial)
# ══════════════════════════════════════════════════════════════════════════════

def rule_chargeback_history(user_id: int, transaction_date: datetime, db: Session) -> str | None:
    """Blocks user with prior chargeback history (without data leakage)."""
    hit = (
        db.query(Transaction)
        .filter(
            Transaction.user_id == user_id,
            Transaction.has_cbk == True,
            Transaction.transaction_date < transaction_date,
        )
        .first()
    )
    return "User with previous chargeback" if hit else None


def rule_velocity(user_id: int, transaction_date: datetime, db: Session) -> str | None:
    """Blocks excess sequential transactions in the short term."""
    window_start = transaction_date - timedelta(minutes=VELOCITY_WINDOW_MIN)
    count = (
        db.query(Transaction)
        .filter(
            Transaction.user_id == user_id,
            Transaction.transaction_date >= window_start,
            Transaction.transaction_date < transaction_date,
        )
        .count()
    )
    if count >= VELOCITY_MAX_TXN:
        return f"Velocity: {count + 1} transactions in the last {VELOCITY_WINDOW_MIN} min"
    return None


def rule_high_amount(amount: float) -> str | None:
    """Blocks a single transaction exceeding the strict ceiling (p95 of the dataset)."""
    if amount > AMOUNT_LIMIT:
        return f"Amount R${amount:.2f} above the limit of R${AMOUNT_LIMIT:.2f}"
    return None


def rule_amount_velocity(user_id: int, transaction_date: datetime, amount: float, db: Session) -> str | None:
    """Blocks accumulated amount (current + recent history) above the ceiling
    within a short time window — catches fractioned/structured amounts that
    individually pass rule_high_amount (e.g. 3x R$2,000 in a few minutes)."""
    window_start = transaction_date - timedelta(minutes=ACCUMULATED_WINDOW_MIN)
    accumulated = (
        db.query(func.sum(Transaction.transaction_amount))
        .filter(
            Transaction.user_id == user_id,
            Transaction.transaction_date >= window_start,
            Transaction.transaction_date < transaction_date,
        )
        .scalar()
    )
    accumulated = float(accumulated) if accumulated is not None else 0.0

    total = accumulated + amount
    if total > ACCUMULATED_AMOUNT_LIMIT:
        return (
            f"Accumulated amount R${total:.2f} in {ACCUMULATED_WINDOW_MIN} min "
            f"exceeds limit of R${ACCUMULATED_AMOUNT_LIMIT:.2f}"
        )
    return None


# ══════════════════════════════════════════════════════════════════════════════
# LAYER 2 — Risk Scoring
# ══════════════════════════════════════════════════════════════════════════════

def score_shared_device(device_id: int | None, user_id: int, transaction_date: datetime, db: Session) -> tuple[int, str | None]:
    """Device associated with multiple previous users (suspected emulator/bot)."""
    if device_id is None:
        return 0, None

    other_user = (
        db.query(Transaction)
        .filter(
            Transaction.device_id == device_id,
            Transaction.user_id != user_id,
            Transaction.transaction_date < transaction_date,
        )
        .first()
    )
    if other_user:
        return 30, "Device associated with multiple users"
    return 0, None


def score_high_risk_hour(transaction_date: datetime) -> tuple[int, str | None]:
    """Transactions during late-night hours with statistically higher fraud rate."""
    if transaction_date.hour in HIGH_RISK_HOURS:
        return 20, f"High-risk hour ({transaction_date.hour}h)"
    return 0, None


def score_shared_card(card_number: str, user_id: int, transaction_date: datetime, db: Session) -> tuple[int, str | None]:
    """Card associated with another user in previous history."""
    other_user = (
        db.query(Transaction)
        .filter(
            Transaction.card_number == card_number,
            Transaction.user_id != user_id,
            Transaction.transaction_date < transaction_date,
        )
        .first()
    )
    if other_user:
        return 35, "Card associated with another user"
    return 0, None


def score_near_velocity(user_id: int, transaction_date: datetime, db: Session) -> tuple[int, str | None]:
    """Recent transaction between 5 and 15 minutes."""
    window_start = transaction_date - timedelta(minutes=15)
    recent = (
        db.query(Transaction)
        .filter(
            Transaction.user_id == user_id,
            Transaction.transaction_date >= window_start,
            Transaction.transaction_date < transaction_date,
        )
        .first()
    )
    if recent:
        return 20, "Recent transaction in the last 15 min"
    return 0, None


def score_elevated_amount(amount: float) -> tuple[int, str | None]:
    """Elevated amount (between p75 of R$981 and p95 of R$2775)."""
    if 981.0 < amount <= AMOUNT_LIMIT:
        return 15, f"Elevated amount R${amount:.2f} (between p75 and p95)"
    return 0, None


# ══════════════════════════════════════════════════════════════════════════════
# Main Decision Engine
# ══════════════════════════════════════════════════════════════════════════════

def evaluate(payload, db: Session) -> dict:
    hard_denials = []

    # Layer 1 — Hard Rules
    for check in [
        rule_chargeback_history(payload.user_id, payload.transaction_date, db),
        rule_velocity(payload.user_id, payload.transaction_date, db),
        rule_high_amount(payload.transaction_amount),
        rule_amount_velocity(payload.user_id, payload.transaction_date, payload.transaction_amount, db),
    ]:
        if check:
            hard_denials.append(check)

    if hard_denials:
        return {
            "recommendation": "deny",
            "score": 100,
            "reasons": hard_denials,
        }

    # Layer 2 — Behavioral Score
    total_score = 0
    score_reasons = []

    for points, reason in [
        score_shared_device(payload.device_id, payload.user_id, payload.transaction_date, db),
        score_high_risk_hour(payload.transaction_date),
        score_shared_card(payload.card_number, payload.user_id, payload.transaction_date, db),
        score_near_velocity(payload.user_id, payload.transaction_date, db),
        score_elevated_amount(payload.transaction_amount),
    ]:
        total_score += points
        if reason:
            score_reasons.append(reason)

    total_score = min(total_score, 100)

    if total_score >= SCORE_DENY_THRESHOLD:
        return {
            "recommendation": "deny",
            "score": total_score,
            "reasons": score_reasons,
        }

    return {
        "recommendation": "approve",
        "score": total_score,
        "reasons": score_reasons,
    }