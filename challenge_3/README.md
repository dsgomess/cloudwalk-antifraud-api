# Challenge 3 — Anti-Fraud API

## 1. Overview

This project implements a real-time anti-fraud API as part of the CloudWalk Software Engineer Test.

The system receives transaction information and evaluates its risk before authorization, returning a recommendation to either:

* `approve`
* `deny`

The solution combines deterministic anti-fraud rules with a behavioral risk score.

The system also supports asynchronous chargeback notifications, allowing historical chargeback information to influence future transaction decisions.

---

## 2. Objectives

The implementation addresses the mandatory requirements defined in the challenge:

1. Reject a transaction when a user is attempting too many transactions within a short period.
2. Reject transactions when the accumulated transaction amount exceeds a defined threshold within a time window.
3. Reject transactions when the user has a previous chargeback.

The solution also considers additional behavioral signals such as:

* Shared devices between users.
* Shared cards between users.
* High-risk transaction hours.
* Recent transaction activity.
* Elevated transaction amounts.

---

## 3. Solution Approach

The anti-fraud engine is divided into two layers.

### Layer 1 — Hard Rules

Hard rules represent conditions considered sufficiently risky to immediately deny a transaction.

The current implementation checks:

1. Previous chargeback history.
2. Transaction velocity.
3. Individual transaction amount.
4. Accumulated transaction amount within a time window.

If one or more hard rules are triggered, the transaction receives:

```json
{
  "recommendation": "deny",
  "score": 100
}
```

The triggered rules are also returned in the `reasons` field.

### Layer 2 — Behavioral Risk Score

If no hard rule is triggered, the transaction is evaluated using a risk score.

Each behavioral signal contributes a predefined number of points.

The final score is capped at 100.

Transactions with a score greater than or equal to the configured denial threshold are denied.

Otherwise, they are approved.

---

## 4. Anti-Fraud Rules

### 4.1 Previous Chargeback

A transaction is rejected when the user has a previous transaction marked with:

```text
has_cbk = true
```

The historical chargeback must have occurred before the current transaction timestamp.

This temporal condition is intentional and prevents data leakage.

The anti-fraud engine must only use information that would have been available at the time of the decision.

The rule is particularly important because chargeback information may arrive days after the original transaction.

Example:

```text
Transaction A
    |
    | Approved
    |
    v
Chargeback notification
    |
    v
Transaction A marked as has_cbk = true
    |
    v
Future transaction from same user
    |
    v
DENY
```

---

### 4.2 Transaction Velocity

The system checks the number of previous transactions made by the same user within a short time window.

Current configuration:

```text
Window: 5 minutes
Maximum previous transactions: 3
```

If the user attempts another transaction after reaching the configured limit, the transaction is denied.

This rule is designed to detect rapid transaction bursts that may indicate automated activity, account takeover, or other suspicious behavior.

---

### 4.3 Individual Transaction Amount

The system also checks whether the current transaction exceeds the configured individual transaction threshold.

The threshold was derived from the exploratory analysis performed in Challenge 2.

Current configuration:

```text
P95 threshold: R$ 2,775
```

Transactions above this threshold are denied.

This rule is complemented by the accumulated amount rule described below.

---

### 4.4 Accumulated Transaction Amount

To detect transaction splitting or structured attempts to bypass an individual transaction limit, the system also evaluates the total amount spent by the same user within a defined time window.

Current configuration:

```text
Window: 10 minutes
Maximum accumulated amount: R$ 5,000
```

The current transaction amount is added to the user's recent transaction history.

If the resulting total exceeds the threshold, the transaction is denied.

For example:

```text
Transaction 1 → R$ 2,000
Transaction 2 → R$ 2,000
Transaction 3 → R$ 1,500
                     --------
Total             R$ 5,500
```

The third transaction would be rejected because the accumulated amount exceeds the configured limit.

This rule complements the individual transaction amount rule and addresses transactions that individually appear acceptable but become suspicious when analyzed together.

---

## 5. Risk Scoring

When no hard rule is triggered, the system evaluates additional behavioral signals.

| Risk signal                           | Score |
| ------------------------------------- | ----: |
| Device associated with multiple users |   +30 |
| Transaction during high-risk hours    |   +20 |
| Card associated with another user     |   +35 |
| Recent transaction within 15 minutes  |   +20 |
| Elevated transaction amount           |   +15 |

The current denial threshold is:

```text
Score >= 70 → deny
Score < 70  → approve
```

The final score is capped at 100.

### High-Risk Hours

Transactions occurring between:

```text
22:00 and 04:59
```

receive an additional risk score.

This signal was derived from the behavioral patterns observed during the exploratory analysis.

It is not used as an automatic denial rule because a transaction occurring at a high-risk hour is not necessarily fraudulent by itself.

---

## 6. Why Use Hard Rules and Risk Scoring?

The combination provides two different mechanisms for fraud detection.

Hard rules are appropriate for situations where the available information provides a strong reason to reject the transaction.

Risk scoring is useful when several weaker signals need to be combined.

For example:

```text
Shared device       +30
High-risk hour      +20
Elevated amount     +15
------------------------
Total                65
```

The transaction would remain approved because the score is below the denial threshold.

However:

```text
Shared device       +30
Shared card         +35
High-risk hour      +20
------------------------
Total                85
```

The transaction would be denied.

This approach avoids relying on a single weak signal while still allowing strong combinations of risk factors to influence the decision.

---

## 7. Architecture

The project is organized into separate components:

```text
challenge_3/
├── app/
│   ├── database.py
│   ├── fraud_engine.py
│   ├── main.py
│   ├── schemas.py
│   └── __init__.py
├── scripts/
│   └── load_data.py
├── README.md
└── .gitignore
```

### `main.py`

Responsible for:

* FastAPI application setup.
* HTTP endpoints.
* Request handling.
* Database dependency injection.
* Transaction persistence.
* HTTP error handling.

### `fraud_engine.py`

Contains the anti-fraud decision logic:

* Hard rules.
* Risk scoring.
* Transaction history analysis.
* Final approve/deny decision.

### `database.py`

Responsible for:

* SQLAlchemy configuration.
* Database connection.
* Transaction model.
* Database indexes.
* Session management.

### `schemas.py`

Contains the Pydantic models responsible for:

* Request validation.
* Response validation.
* Chargeback update validation.
* API documentation examples.

### `load_data.py`

Loads the hypothetical transaction dataset provided by CloudWalk into the local database so that historical transaction behavior can be used by the anti-fraud engine.

---

## 8. Database

The application uses SQLAlchemy as its database abstraction layer.

SQLite is used by default for local development:

```text
sqlite:///./antifraud.db
```

The database configuration can also be changed through the `DATABASE_URL` environment variable, allowing the application to be adapted to a database such as PostgreSQL.

The transaction table stores information such as:

* Transaction ID.
* Merchant ID.
* User ID.
* Card number.
* Device ID.
* Transaction timestamp.
* Transaction amount.
* Anti-fraud recommendation.
* Chargeback status.

---

## 9. Database Indexing

The application uses composite indexes to reduce the cost of the historical queries used by the anti-fraud engine.

Examples include:

```text
(user_id, transaction_date)
(user_id, has_cbk, transaction_date)
(card_number, user_id, transaction_date)
(device_id, user_id, transaction_date)
```

These indexes support the main queries used for:

* Transaction velocity.
* Previous chargebacks.
* Shared cards.
* Shared devices.
* Historical transaction analysis.

This is particularly important for a real-time anti-fraud system because the decision should be made with low latency.

---

## 10. API Endpoints

### `GET /`

Basic API status endpoint.

Example response:

```json
{
  "message": "Anti-Fraud API is running"
}
```

---

### `GET /health`

Health check endpoint.

Example response:

```json
{
  "status": "ok"
}
```

---

### `POST /transactions`

Main anti-fraud endpoint.

It receives transaction information and returns an approve/deny recommendation.

#### Request

```json
{
  "transaction_id": 9599001,
  "merchant_id": 29744,
  "user_id": 11111,
  "card_number": "434505******0001",
  "transaction_date": "2019-11-15T23:00:00",
  "transaction_amount": 500.00,
  "device_id": 285475
}
```

#### Response

```json
{
  "transaction_id": 9599001,
  "recommendation": "approve",
  "score": 20,
  "reasons": [
    "High-risk hour (23h)"
  ]
}
```

The response contains the reasons that contributed to the risk decision.

---

### `PATCH /transactions/{transaction_id}/chargeback`

Updates the chargeback status of an existing transaction.

This endpoint represents the asynchronous nature of chargeback information.

#### Request

```json
{
  "has_cbk": true
}
```

#### Response

```json
{
  "transaction_id": 9599001,
  "has_cbk": true,
  "status": "updated"
}
```

Once the historical transaction is marked as a chargeback, future transactions from the same user can be rejected by the previous-chargeback rule.

---

### `GET /users/{user_id}/risk`

Returns a summary of the user's historical risk profile.

Example:

```json
{
  "user_id": 11111,
  "total_transactions": 10,
  "chargebacks": 1,
  "denied": 3,
  "chargeback_rate": 10.0
}
```

This endpoint is not required by the challenge but was included to provide basic risk intelligence and observability.

---

## 11. Installation

### Requirements

* Python 3.10+
* pip

Install the project dependencies:

```bash
pip install -r requirements.txt
```

---

## 12. Loading the Dataset

The project includes the transactional dataset provided by the challenge:

```text
data/transactional-sample.csv
```

The dataset should be loaded before running scenarios that depend on historical transaction behavior.

Run:

```bash
python challenge_3/scripts/load_data.py
```

The script:

1. Reads the CSV file.
2. Validates the expected columns.
3. Converts values to the appropriate data types.
4. Creates the database tables if necessary.
5. Inserts historical transactions.
6. Skips transactions that have already been loaded.

The script is designed to be safe to run more than once without duplicating transactions.

---

## 13. Running the API

From the project root, run:

```bash
uvicorn challenge_3.app.main:app --reload
```

The API will be available at:

```text
http://127.0.0.1:8000
```

Interactive API documentation is available at:

```text
http://127.0.0.1:8000/docs
```

The `/docs` interface can be used to manually test the API endpoints.

---

## 14. Example Anti-Fraud Flow

A simplified example of the complete lifecycle is:

```text
                    New Transaction
                           |
                           v
                   POST /transactions
                           |
                           v
                  Input Validation
                           |
                           v
                    Hard Rules
                     /       \
                  Hit         No Hit
                   |             |
                   v             v
                 DENY        Risk Scoring
                                 |
                          +------+------+
                          |             |
                       Score >= 70   Score < 70
                          |             |
                          v             v
                        DENY          APPROVE
```

After an approved transaction, a chargeback notification may arrive later:

```text
Approved Transaction
        |
        v
Chargeback notification
        |
        v
PATCH /transactions/{id}/chargeback
        |
        v
Historical record updated
        |
        v
Future transaction
        |
        v
Previous chargeback detected
        |
        v
DENY
```

---

## 15. Security Considerations

The API validates incoming payloads using Pydantic.

The request schema:

* Requires positive identifiers.
* Requires a positive transaction amount.
* Validates the transaction timestamp.
* Limits the card number field length.
* Rejects unexpected fields.

Card information should be masked or tokenized in a production environment.

The sample dataset uses masked card numbers, and the system does not require the storage of a raw card number for the implemented rules.

A production implementation should additionally consider:

* Tokenization of card data.
* Encryption at rest and in transit.
* Authentication and authorization.
* Rate limiting.
* Secrets management.
* Audit logging.
* PCI DSS requirements.

---

## 16. Latency Considerations

The anti-fraud decision is intended to happen before transaction authorization, so latency is an important architectural concern.

The implementation addresses this by:

* Keeping the decision engine in-process.
* Using database indexes for historical lookups.
* Limiting historical queries to relevant time windows where possible.
* Performing database aggregation for accumulated transaction amounts.
* Avoiding unnecessary data retrieval.
* Returning the decision immediately after the required checks.

The composite indexes are particularly relevant for velocity, chargeback, card, and device history queries.

For a production-scale environment, the SQLite implementation would be replaced by a scalable transactional database and additional caching or precomputed risk features could be considered.

---

## 17. Idempotency and Concurrency

Transactions are uniquely identified by `transaction_id`.

If a transaction has already been processed, the API returns:

```text
409 Conflict
```

This prevents the same transaction from being processed multiple times.

The database also enforces uniqueness at the database level, providing protection against concurrent requests attempting to insert the same transaction simultaneously.

---

## 18. Error Handling

The API returns appropriate HTTP errors for common failure scenarios.

Examples include:

```text
409 Conflict
```

when a transaction has already been processed.

```text
404 Not Found
```

when a chargeback update references an unknown transaction.

```text
422 Unprocessable Entity
```

when the request payload fails schema validation.

```text
500 Internal Server Error
```

when an unexpected database persistence error occurs.

---

## 19. Design Decisions

### Rule-based + score-based approach

A hybrid approach was chosen because the challenge allows both rule-based and score-based methods.

Hard rules provide deterministic protection for high-confidence risk situations, while scoring allows multiple weaker behavioral signals to be combined.

### Historical chargebacks

Chargebacks are treated as delayed feedback.

The system only considers chargebacks from transactions that occurred before the transaction currently being evaluated, preventing future information from leaking into past decisions.

### SQLite

SQLite was selected for simplicity and reproducibility during local evaluation.

The database configuration is environment-based, allowing the same application to be adapted to another relational database in a production environment.

### Explainable decisions

The API returns a list of `reasons` along with the recommendation.

This makes the decision easier to inspect and debug compared with returning only a binary result.

---

## 20. Limitations and Future Improvements

This implementation is intentionally designed as a simple anti-fraud solution for the challenge rather than a production-ready fraud platform.

Potential improvements include:

* Replace static thresholds with continuously calibrated thresholds.
* Add velocity checks across multiple dimensions, such as merchant, device, card, and IP address.
* Add geolocation and IP reputation signals.
* Add behavioral profiles for users and merchants.
* Introduce a machine learning model trained on historical fraud outcomes.
* Use feature stores for real-time risk features.
* Add Redis or another low-latency cache for frequently accessed risk information.
* Replace SQLite with a production-grade relational database.
* Add authentication and authorization.
* Add structured logging and monitoring.
* Add automated unit and integration tests.
* Add rate limiting.
* Introduce a model/rule versioning strategy.
* Monitor false positives and false negatives.

---

## 21. Conclusion

The implemented solution provides a simple and explainable anti-fraud mechanism capable of making real-time transaction decisions.

It combines deterministic rules for high-confidence risk scenarios with behavioral risk scoring for less certain cases.

The solution also considers the asynchronous nature of chargebacks and explicitly prevents historical data from occurring after the evaluated transaction from influencing the decision.

The architecture separates API handling, data persistence, validation, and fraud decision logic, making the implementation easier to maintain and extend.
