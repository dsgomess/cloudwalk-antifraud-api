# Challenge 1 — Understand the Industry

## 1. Money Flow and Information Flow in the Acquiring Market

The acquiring ecosystem involves several participants working together to authorize, process, and settle card transactions. The main participants are:

* **Cardholder:** the customer who owns and uses the payment card.
* **Merchant:** the business accepting the payment.
* **Acquirer:** the institution responsible for acquiring and processing card transactions on behalf of the merchant.
* **Card Network:** the payment network, such as Visa or Mastercard, that connects the acquirer and issuer.
* **Issuer:** the financial institution that issued the card to the cardholder.

### Information Flow

The transaction starts when the cardholder attempts to make a purchase at a merchant.

A simplified authorization flow is:

```text
Cardholder
    |
    | Transaction
    v
Merchant
    |
    | Authorization request
    v
Acquirer
    |
    | Authorization request
    v
Card Network
    |
    | Authorization request
    v
Issuer
    |
    | Approval / Decline
    v
Card Network
    |
    v
Acquirer
    |
    v
Merchant
    |
    v
Cardholder
```

The merchant sends the transaction information to the acquirer. The acquirer forwards the authorization request through the card network to the issuer.

The issuer evaluates the transaction based on factors such as available credit, card status, transaction information, and its own risk and fraud detection mechanisms. It then returns an approval or decline response through the same chain.

It is important to distinguish **authorization from settlement**. Authorization determines whether the transaction can proceed, while settlement is the subsequent financial process through which the corresponding funds are transferred between the participants.

### Money Flow

After the transaction is authorized and captured, the financial settlement occurs between the participants.

A simplified representation is:

```text
Issuer
   |
   | Funds
   v
Card Network
   |
   v
Acquirer
   |
   v
Merchant
```

The merchant receives the transaction amount according to the applicable settlement process, with fees and other adjustments potentially deducted according to the commercial agreements and payment scheme rules.

Therefore, the information flow is primarily concerned with **communicating and authorizing the transaction**, while the money flow is concerned with **settling the financial value of the transaction**.

---

## 2. Acquirer, Sub-acquirer and Payment Gateway

Although these participants can be involved in the same payment ecosystem, they have different responsibilities.

### Acquirer

The **acquirer** is the institution that provides acquiring services to merchants and processes their card transactions.

Its responsibilities can include:

* Receiving transaction requests from merchants or payment intermediaries.
* Processing authorization requests.
* Communicating with card networks.
* Handling transaction capture and settlement processes.
* Managing aspects of the merchant relationship.
* Supporting processes such as chargebacks and transaction reconciliation.

A simplified flow is:

```text
Merchant
    |
    v
Acquirer
    |
    v
Card Network
    |
    v
Issuer
```

### Sub-acquirer

A **sub-acquirer** acts as an intermediary between merchants and an acquirer.

It can provide merchants with payment acceptance capabilities while relying on an acquirer or other payment infrastructure to connect to the card networks.

A simplified flow is:

```text
Merchant
    |
    v
Sub-acquirer
    |
    v
Acquirer
    |
    v
Card Network
    |
    v
Issuer
```

The sub-acquirer can therefore abstract part of the complexity involved in connecting merchants to the acquiring ecosystem.

### Payment Gateway

A **payment gateway** is primarily a technology layer responsible for securely transmitting payment information between the merchant's system and the payment processing infrastructure.

For example:

```text
Merchant
    |
    v
Payment Gateway
    |
    v
Acquirer / Payment Processor
    |
    v
Card Network
    |
    v
Issuer
```

Unlike an acquirer, a gateway's primary role is technological rather than financial settlement.

A gateway can provide capabilities such as:

* Payment API integration.
* Secure transmission of payment information.
* Transaction routing.
* Integration with different payment providers.
* Support for different payment methods.

The exact responsibilities can vary depending on the business model and architecture.

### Comparison

| Responsibility              | Acquirer                 | Sub-acquirer                                   | Payment Gateway                      |
| --------------------------- | ------------------------ | ---------------------------------------------- | ------------------------------------ |
| Transaction processing      | Yes                      | Yes, depending on the model                    | Primarily as a technology layer      |
| Merchant relationship       | Yes                      | Yes                                            | May have                             |
| Connection to card networks | Yes                      | Usually through an acquirer                    | Usually through a processor/acquirer |
| Financial settlement        | Yes                      | May depend on the acquiring structure          | Not its primary responsibility       |
| Main role                   | Acquiring and processing | Intermediation between merchants and acquirers | Payment technology and integration   |

These models are not mutually exclusive. A payment ecosystem can contain multiple layers depending on the merchant's needs and the architecture of the payment provider.

---

## 3. Chargebacks, Cancellations and Fraud

### Cancellation

A **cancellation** is the reversal of a transaction initiated through the normal transaction process, generally by the merchant or payment system before the transaction has been fully settled or according to the applicable cancellation rules.

For example, a merchant may cancel a transaction because the customer requested a cancellation or because the order could not be fulfilled.

The important characteristic is that the cancellation occurs as part of the normal transaction lifecycle and does not necessarily indicate fraudulent activity.

### Chargeback

A **chargeback** occurs when a cardholder disputes a transaction through the card issuer.

The issuer can initiate a dispute process according to the rules of the relevant card network. If the dispute is accepted, the transaction amount can be reversed, creating a financial impact for the merchant and potentially other participants in the payment ecosystem.

A simplified flow is:

```text
Transaction
    |
    v
Transaction is approved
    |
    v
Cardholder disputes transaction
    |
    v
Issuer starts dispute process
    |
    v
Chargeback
    |
    v
Financial impact on merchant / acquiring ecosystem
```

A chargeback is therefore different from a simple cancellation because it is associated with a formal dispute process and can occur after the original transaction has already been authorized and completed.

### Fraud

**Fraud** occurs when a transaction is performed without legitimate authorization or through deceptive or unauthorized behavior.

For example, a fraudster may obtain someone else's card information and use it to perform transactions.

From an acquiring perspective, fraud prevention is particularly challenging because the anti-fraud decision needs to happen **before the transaction is authorized**, while some fraud-related information may only become available later.

### Relationship Between Fraud and Chargebacks

Fraud and chargebacks are closely related but are not the same thing.

A fraudulent transaction can initially be approved because the payment system does not have enough information to identify it as fraudulent at authorization time.

Later, the legitimate cardholder may identify the transaction and dispute it. This can result in a chargeback.

The lifecycle can therefore look like:

```text
Potentially fraudulent transaction
            |
            v
     Authorization
            |
            v
        Approved
            |
            v
Cardholder identifies fraud
            |
            v
        Dispute
            |
            v
       Chargeback
```

This creates an important challenge for anti-fraud systems: **the feedback signal may arrive after the original decision has already been made**.

For this reason, historical chargeback information can become a valuable risk signal for future transactions.

For example, if a user has previously generated a chargeback, a future transaction from the same user may deserve additional scrutiny or may be rejected depending on the risk policy.

---

## Conclusion

The acquiring ecosystem consists of multiple participants responsible for different parts of the payment lifecycle. The information flow enables transaction authorization and communication between the merchant, acquirer, card network, and issuer, while the money flow is related to the subsequent settlement of the transaction.

From an anti-fraud perspective, one of the most important characteristics of the ecosystem is the difference between **real-time authorization decisions and delayed fraud feedback**.

A transaction must receive an approval or denial decision before authorization, while a chargeback can occur days after the original transaction. Therefore, an effective anti-fraud system should combine information available at transaction time with historical behavioral signals, such as previous chargebacks, transaction frequency, transaction amounts, and other risk indicators.

This distinction is particularly relevant to the anti-fraud solution implemented in **Challenge 3**, where the goal is to make a real-time approve/deny recommendation while considering both current transaction characteristics and historical risk information.
