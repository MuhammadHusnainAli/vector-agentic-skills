# C4 Notation and DSL

## Abstractions

| Abstraction | Definition | Examples |
|-------------|------------|----------|
| Person | Human user/role | Customer, Support agent |
| Software system | Highest level of abstraction delivering value; owned by one team | Online shop, Payment provider |
| Container | Separately runnable/deployable unit or data store | SPA, mobile app, API service, worker, PostgreSQL database, S3 bucket, Kafka topic group |
| Component | Grouping of related functionality behind an interface inside a container | Checkout controller + service, Payment gateway adapter |

"Container" is not Docker: a serverless function, a database schema or a browser SPA is a container.

## Notation checklist (Simon Brown)

- [ ] Title with diagram type and scope ("Container diagram for Online Shop")
- [ ] Key/legend explaining shapes, colours, line styles
- [ ] Every element: name, type, technology (for containers/components), short responsibility
- [ ] Every relationship: unidirectional arrow with a label describing intent ("Places orders using") and technology
      ("JSON/HTTPS", "Kafka", "JDBC")
- [ ] Acronyms explained; no unexplained colours
- [ ] One abstraction level per diagram
- [ ] Fits on a screen; split if more than ~20 elements

## Structurizr DSL

```
workspace "Online Shop" {
  model {
    customer = person "Customer" "Buys products online."
    shop = softwareSystem "Online Shop" "Lets customers browse and buy products." {
      spa = container "Web App" "Product browsing and checkout." "React, TypeScript"
      api = container "Shop API" "Catalogue, cart and order use cases." "Kotlin, Spring Boot"
      worker = container "Order Worker" "Processes orders asynchronously." "Kotlin"
      db = container "Shop Database" "Products, carts, orders." "PostgreSQL 17" "Database"
      bus = container "Event Bus" "Order and payment events." "Kafka" "Queue"
    }
    psp = softwareSystem "Payment Provider" "Card payments." "External"
    email = softwareSystem "Email Service" "Transactional email." "External"

    customer -> spa "Browses and buys using" "HTTPS"
    spa -> api "Calls" "JSON/HTTPS"
    api -> db "Reads from and writes to" "JDBC"
    api -> bus "Publishes OrderPlaced to" "Kafka"
    worker -> bus "Consumes order events from" "Kafka"
    worker -> psp "Captures payments using" "HTTPS"
    worker -> email "Sends confirmations using" "HTTPS"
  }
  views {
    systemContext shop "Context" { include * autolayout lr }
    container shop "Containers" { include * autolayout lr }
    styles {
      element "Database" { shape cylinder }
      element "Queue" { shape pipe }
      element "External" { background #999999 }
    }
  }
}
```
Render with Structurizr Lite/cloud, or export to PlantUML/Mermaid (`structurizr-cli export`).

## Tooling

| Tool | Strength | Trade-off |
|------|----------|-----------|
| Structurizr DSL | One model, many views, consistent | Own tool/renderer |
| PlantUML + C4-PlantUML | Widely supported, many renderers | Per-diagram duplication |
| Mermaid C4 | Renders in GitHub/GitLab Markdown | C4 support experimental, limited layout |
| D2 | Good layouts, modern syntax | No native C4 semantics (use styles) |
| IcePanel, draw.io C4 shapes | Visual editing | Harder to keep as code |

## Sources

Simon Brown, c4model.com and *The C4 model for visualising software architecture*; Structurizr DSL documentation;
C4-PlantUML (plantuml-stdlib/C4-PlantUML).
