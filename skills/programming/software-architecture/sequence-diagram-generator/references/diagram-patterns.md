# Diagram Patterns

## Checkout with failure paths (Mermaid)

```mermaid
sequenceDiagram
  autonumber
  actor C as Customer
  participant W as Web App
  participant A as Order API
  participant P as Payment Provider
  participant K as Kafka
  participant F as Fulfilment Worker

  C->>W: Place order
  W->>+A: POST /orders (Idempotency-Key)
  Note over A: DB transaction: insert order PENDING + outbox row
  A->>+P: Authorise payment (timeout 5 s)
  alt authorised
    P-->>A: auth_id
    A-->>W: 201 Created (PENDING)
  else declined
    P-->>A: declined
    A-->>W: 402 Payment declined
  else timeout
    A->>P: Get payment by idempotency key
    P-->>A: status
    Note over A: resolve before replying; never double-charge
  end
  deactivate P
  deactivate A
  A-)K: OrderPlaced (via outbox relay)
  K-)F: OrderPlaced
  loop retry with backoff, max 5
    F->>F: Reserve stock
  end
  F-)K: StockReserved
```

## PlantUML equivalent (excerpt)

```plantuml
@startuml
autonumber
actor Customer
participant "Order API" as A
participant "Payment Provider" as P
Customer -> A : POST /orders
activate A
A -> P : authorise (timeout 5 s)
alt authorised
  P --> A : auth_id
else declined
  P --> A : declined
end
A --> Customer : 201 / 402
deactivate A
A ->> "Kafka" : OrderPlaced
@enduml
```

## Patterns to show explicitly

| Pattern | How |
|---------|-----|
| Retries | `loop` with the policy in the label |
| Timeouts | Label with the timeout; `alt timeout` branch |
| Idempotency | Note with the key used |
| Transactions | Note spanning the operations inside |
| Async + eventual consistency | `-)` arrows, separate phase after the response |
| Parallel fan-out | `par` blocks |
| Compensation | `alt failure` branch with compensating calls in reverse order |

## OAuth 2.0 authorization code + PKCE (outline)

User -> App: login; App -> Browser: redirect to /authorize (code_challenge); Browser -> AS: authenticate + consent;
AS -> Browser: redirect with code; Browser -> App: code; App -> AS: /token (code, code_verifier); AS -> App: tokens.
