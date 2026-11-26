# Diagram Examples

## Mermaid C4 (container)

```mermaid
C4Container
  title Container diagram for Online Shop
  Person(customer, "Customer", "Buys products online")
  System_Boundary(shop, "Online Shop") {
    Container(spa, "Web App", "React, TypeScript", "Browsing and checkout")
    Container(api, "Shop API", "Kotlin, Spring Boot", "Catalogue, cart and order use cases")
    Container(worker, "Order Worker", "Kotlin", "Processes orders asynchronously")
    ContainerDb(db, "Shop Database", "PostgreSQL 17", "Products, carts, orders")
    ContainerQueue(bus, "Event Bus", "Kafka", "Order and payment events")
  }
  System_Ext(psp, "Payment Provider", "Card payments")
  Rel(customer, spa, "Browses and buys using", "HTTPS")
  Rel(spa, api, "Calls", "JSON/HTTPS")
  Rel(api, db, "Reads from and writes to", "JDBC")
  Rel(api, bus, "Publishes OrderPlaced to", "Kafka")
  Rel(worker, bus, "Consumes order events from", "Kafka")
  Rel(worker, psp, "Captures payments using", "HTTPS")
```

## PlantUML C4 (system context)

```plantuml
@startuml
!include <C4/C4_Context>
title System Context diagram for Online Shop
Person(customer, "Customer", "Buys products online")
System(shop, "Online Shop", "Lets customers browse and buy products")
System_Ext(psp, "Payment Provider", "Card payments")
System_Ext(email, "Email Service", "Transactional email")
Rel(customer, shop, "Browses and buys using", "HTTPS")
Rel(shop, psp, "Captures payments using", "HTTPS")
Rel(shop, email, "Sends confirmations using", "HTTPS")
SHOW_LEGEND()
@enduml
```

## D2 (container, C4-style)

```d2
title: Container diagram for Online Shop {near: top-center; shape: text; style.font-size: 24}
customer: Customer\n[Person] {shape: person}
shop: Online Shop {
  spa: Web App\n[Container: React]
  api: Shop API\n[Container: Spring Boot]
  db: Shop Database\n[Container: PostgreSQL] {shape: cylinder}
}
customer -> shop.spa: Browses and buys using\n[HTTPS]
shop.spa -> shop.api: Calls\n[JSON/HTTPS]
shop.api -> shop.db: Reads/writes\n[JDBC]
```

## Dynamic view (Structurizr)

```
dynamic shop "PlaceOrder" "Customer places an order" {
  customer -> spa "Submits checkout"
  spa -> api "POST /orders"
  api -> db "Inserts order (PENDING)"
  api -> bus "Publishes OrderPlaced"
  worker -> bus "Consumes OrderPlaced"
  worker -> psp "Captures payment"
  autolayout lr
}
```

## Deployment view (Structurizr)

```
deploymentEnvironment "Production" {
  deploymentNode "AWS eu-west-1" {
    deploymentNode "EKS cluster" { containerInstance api; containerInstance worker }
    deploymentNode "Aurora PostgreSQL" { containerInstance db }
    deploymentNode "MSK" { containerInstance bus }
  }
  deploymentNode "CloudFront + S3" { containerInstance spa }
}
```
