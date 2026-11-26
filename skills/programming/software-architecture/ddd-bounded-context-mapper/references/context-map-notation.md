# Context Map Notation

## Worked example: e-commerce

| Context | Type | Owner |
|---------|------|-------|
| Catalogue | Supporting | Merchandising team |
| Pricing | Core | Pricing team |
| Ordering | Core | Checkout team |
| Fulfilment | Supporting | Logistics team |
| Payments | Generic (PSP) | Payments team wraps Stripe/Adyen |
| Identity | Generic | Platform team (IdP) |
| Legacy ERP | External | Finance IT |

Relationships:
- Catalogue -> Ordering: Open Host Service + Published Language (catalogue events)
- Pricing -> Ordering: Customer-Supplier (Ordering's needs drive Pricing's API)
- Ordering -> Fulfilment: Published Language (OrderPlaced events)
- Payment provider -> Payments: Conformist to the PSP API inside Payments; Payments exposes its own OHS to Ordering
- Legacy ERP -> Fulfilment: Anticorruption Layer in Fulfilment

## Mermaid

```mermaid
flowchart LR
  Catalogue["Catalogue (supporting)"] -- "OHS / PL: catalogue events" --> Ordering["Ordering (core)"]
  Pricing["Pricing (core)"] -- "Customer-Supplier" --> Ordering
  Ordering -- "PL: OrderPlaced" --> Fulfilment["Fulfilment (supporting)"]
  Payments["Payments (generic)"] -- "OHS" --> Ordering
  ERP["Legacy ERP"] -- "ACL" --> Fulfilment
```
Label each edge with the pattern; upstream on the left/top.

## Context Mapper DSL

```
ContextMap ShopMap {
  contains Catalogue, Pricing, Ordering, Fulfilment, Payments, LegacyERP
  Catalogue [U,OHS,PL] -> [D] Ordering
  Pricing [S] -> [C] Ordering
  Ordering [U,PL] -> [D] Fulfilment
  LegacyERP [U] -> [D,ACL] Fulfilment
}
```
Context Mapper (contextmapper.org) generates diagrams and service cut suggestions from this DSL.

## Anticorruption layer design

- Translator from the upstream model to the downstream model (`ErpShipmentRecord -> Shipment`).
- Facade hiding upstream protocol quirks (SOAP, batch files, odd codes).
- Owned by the downstream team; tested with recorded upstream payloads.
- Keep it at the edge: the core never sees upstream types.
