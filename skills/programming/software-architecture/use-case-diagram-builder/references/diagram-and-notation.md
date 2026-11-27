# Diagram and Notation

## Rules

- Rectangle = system boundary, named; actors outside; use cases (ovals) inside.
- Lines connect actors to use cases they participate in (no arrowheads needed; optional arrow from primary actor).
- `<<include>>`: a base use case always uses another (shared mandatory behaviour, e.g. "Authenticate"). Use rarely.
- `<<extend>>`: optional behaviour inserted at an extension point under a condition (e.g. "Apply voucher" extends
  "Check out"). Arrow points from the extension to the base.
- Generalisation: specialised actor or use case ("Admin" is a kind of "Staff member").
- Supporting actors (payment provider, email service) on the right; primary actors on the left.

## PlantUML

```plantuml
@startuml
left to right direction
actor Customer
actor "Support agent" as Agent
actor "Payment provider" as PSP <<system>>
rectangle "Subscription Portal" {
  usecase "Subscribe to a plan" as UC1
  usecase "Renew subscription" as UC2
  usecase "Cancel subscription" as UC3
  usecase "Apply voucher" as UC4
  usecase "Refund a payment" as UC5
}
Customer --> UC1
Customer --> UC2
Customer --> UC3
UC4 .> UC1 : <<extend>>
Agent --> UC5
UC1 --> PSP
UC2 --> PSP
UC5 --> PSP
@enduml
```

## Mermaid (no native use case diagram; flowchart approximation)

```mermaid
flowchart LR
  customer([Customer]) --- uc1
  agent([Support agent]) --- uc5
  subgraph portal["Subscription Portal"]
    uc1(["Subscribe to a plan"])
    uc2(["Renew subscription"])
    uc5(["Refund a payment"])
    uc4(["Apply voucher"]) -. "extend" .-> uc1
  end
  customer --- uc2
  uc1 --- psp([Payment provider])
  uc5 --- psp
```
State in the caption that this is a use case diagram drawn as a flowchart.
