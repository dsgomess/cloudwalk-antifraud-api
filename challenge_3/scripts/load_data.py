from pathlib import Path
import sys

import pandas as pd

# Add project root to Python path
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from challenge_3.app.database import Base, SessionLocal, Transaction, engine


CSV_PATH = PROJECT_ROOT / "data" / "transactional-sample.csv"


def parse_bool(value) -> bool:
    """Convert CSV boolean values into real Python booleans."""
    if isinstance(value, bool):
        return value

    value = str(value).strip().lower()

    if value in {"true", "1", "yes"}:
        return True

    if value in {"false", "0", "no"}:
        return False

    raise ValueError(f"Invalid boolean value: {value}")


def load_transactions():
    if not CSV_PATH.exists():
        raise FileNotFoundError(
            f"Transaction dataset not found: {CSV_PATH}"
        )

    print(f"Loading dataset from: {CSV_PATH}")

    df = pd.read_csv(CSV_PATH)

    # Normalize column names
    df.columns = [
        column.strip().lower()
        for column in df.columns
    ]

    required_columns = {
        "transaction_id",
        "merchant_id",
        "user_id",
        "card_number",
        "transaction_date",
        "transaction_amount",
        "device_id",
        "has_cbk",
    }

    missing_columns = required_columns - set(df.columns)

    if missing_columns:
        raise ValueError(
            f"Missing required columns: {sorted(missing_columns)}"
        )

    print(f"Found {len(df)} transactions.")

    # Create database tables and indexes
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()

    try:
        transactions = []

        for _, row in df.iterrows():
            # Skip transactions that are already in the database
            existing = (
                db.query(Transaction)
                .filter(
                    Transaction.transaction_id
                    == int(row["transaction_id"])
                )
                .first()
            )

            if existing:
                continue

            transaction = Transaction(
                transaction_id=int(row["transaction_id"]),
                merchant_id=int(row["merchant_id"]),
                user_id=int(row["user_id"]),
                card_number=str(row["card_number"]),
                transaction_date=pd.to_datetime(
                    row["transaction_date"]
                ).to_pydatetime(),
                transaction_amount=float(row["transaction_amount"]),
                device_id=(
                    int(row["device_id"])
                    if pd.notna(row["device_id"])
                    else None
                ),
                has_cbk=parse_bool(row["has_cbk"]),

                # Historical transactions from the CSV do not contain
                # an anti-fraud recommendation.
                recommendation="approve",
            )

            transactions.append(transaction)

        if not transactions:
            print("No new transactions to load.")
            return

        db.add_all(transactions)
        db.commit()

        print(
            f"Successfully loaded {len(transactions)} "
            "transactions into the database."
        )

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    load_transactions()

