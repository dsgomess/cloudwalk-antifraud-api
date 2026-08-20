from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, Field, ConfigDict


# ── Enums & Literal Types ───────────────────────────────────────────────────
RecommendationType = Literal["approve", "deny"]


# ── Request: Transaction Analysis ───────────────────────────────────────────
class TransactionRequest(BaseModel):
    transaction_id: int = Field(
        ..., 
        gt=0, 
        description="Unique transaction identifier",
        examples=[9599001]
    )
    merchant_id: int = Field(
        ..., 
        gt=0, 
        description="Merchant identifier",
        examples=[29744]
    )
    user_id: int = Field(
        ..., 
        gt=0, 
        description="User/cardholder identifier",
        examples=[11111]
    )
    card_number: str = Field(
        ..., 
        min_length=12, 
        max_length=20, 
        description="Card number (masked or full)",
        examples=["434505******0001"]
    )
    transaction_date: datetime = Field(
        ..., 
        description="Transaction timestamp in ISO 8601 format",
        examples=["2019-11-15T23:00:00"]
    )
    transaction_amount: float = Field(
        ..., 
        gt=0, 
        description="Transaction amount (must be strictly greater than zero)",
        examples=[500.00]
    )
    device_id: Optional[int] = Field(
        default=None, 
        gt=0, 
        description="Unique device identifier (optional)",
        examples=[285475]
    )

    model_config = ConfigDict(
        extra="forbid",  # Reject unknown fields in payload
        json_schema_extra={
            "example": {
                "transaction_id": 9599001,
                "merchant_id": 29744,
                "user_id": 11111,
                "card_number": "434505******0001",
                "transaction_date": "2019-11-15T23:00:00",
                "transaction_amount": 500.00,
                "device_id": 285475
            }
        }
    )


# ── Response: Anti-Fraud Decision ───────────────────────────────────────────
class TransactionResponse(BaseModel):
    transaction_id: int = Field(..., description="Evaluated transaction ID")
    recommendation: RecommendationType = Field(..., description="Final decision: approve or deny")
    score: int = Field(..., ge=0, le=100, description="Risk score from 0 to 100")
    reasons: list[str] = Field(default_factory=list, description="List of identified risk factors")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "transaction_id": 9599001,
                "recommendation": "approve",
                "score": 20,
                "reasons": ["High-risk hour (23h)"]
            }
        }
    )


# ── Request: Chargeback Update (Asynchronous) ───────────────────────────────
class ChargebackUpdate(BaseModel):
    has_cbk: bool = Field(..., description="Chargeback status reported by the issuer")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "has_cbk": True
            }
        }
    )


# ── Response: User Risk Profile ─────────────────────────────────────────────
class UserRiskResponse(BaseModel):
    user_id: int
    total_transactions: int
    chargebacks: int
    denied: int
    chargeback_rate: float