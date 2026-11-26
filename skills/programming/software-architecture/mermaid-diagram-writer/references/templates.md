# Templates

## Flowchart with boundaries

```mermaid
flowchart LR
  accTitle: Order processing
  accDescr: Orders flow from the API through Kafka to the fulfilment worker.
  user([Customer]) --> api
  subgraph shop["Online Shop"]
    direction LR
    api["Order API"] --> db[("Orders DB")]
    api -- "OrderPlaced" --> bus{{"Kafka"}}
    bus --> worker["Fulfilment worker"]
  end
  worker --> psp["Payment provider"]
  classDef external stroke-dasharray: 5 5
  class psp,user external
```

## State machine

```mermaid
stateDiagram-v2
  [*] --> Draft
  Draft --> Submitted: submit
  Submitted --> Approved: approve
  Submitted --> Rejected: reject
  Rejected --> Draft: revise
  Approved --> [*]
  note right of Submitted: reviewer must differ from author
```

## Entity relationship

```mermaid
erDiagram
  CUSTOMER ||--o{ ORDER : places
  ORDER ||--|{ ORDER_LINE : contains
  PRODUCT ||--o{ ORDER_LINE : "appears in"
  ORDER {
    uuid id PK
    uuid customer_id FK
    text status
    numeric total
  }
```

## Class diagram

```mermaid
classDiagram
  class Order {
    +OrderId id
    +place()
    +cancel(reason)
  }
  class OrderRepository {
    <<interface>>
    +get(id) Order
    +save(order)
  }
  OrderRepository ..> Order
```

## Gantt

```mermaid
gantt
  title Migration plan
  dateFormat YYYY-MM-DD
  section Extraction
  Notifications service :done, n1, 2026-09-01, 21d
  Search via CDC        :active, s1, after n1, 28d
  section Pricing
  Branch by abstraction :p1, after s1, 21d
  Parallel run          :p2, after p1, 14d
```

## Timeline and mindmap

```mermaid
timeline
  title Platform evolution
  2024 : Monolith
  2025 : Modular monolith : First extracted service
  2026 : Event-driven core
```
```mermaid
mindmap
  root((Quality goals))
    Availability
      Multi-AZ
    Performance
      Caching
    Security
      Zero trust
```

## Architecture (newer renderers)

```mermaid
architecture-beta
  group cloud(cloud)[AWS]
  service api(server)[Order API] in cloud
  service db(database)[Orders DB] in cloud
  service queue(server)[Kafka] in cloud
  api:R --> L:db
  api:B --> T:queue
```
