# Aggregate Design

## Finding true invariants

Ask domain experts "what must never be false, even for a second?" vs "what must be true eventually?".

| Rule | True invariant? | Boundary |
|------|-----------------|----------|
| Order lines total equals order total | Yes | Order (lines are inside) |
| Order can't be modified after shipping | Yes | Order (status inside) |
| Customer can't exceed credit limit across all open orders | Often accepted as eventual (check + compensate) | Separate Credit aggregate reserving amounts |
| Product stock can't go negative | Depends: overselling may be acceptable with backorders | Inventory per SKU/warehouse, not inside Product |
| Username unique | Yes, but across all users: enforce with a DB unique constraint, not an aggregate |

## Example: splitting a bloated Order

Before: `Order { customer: Customer, lines: [ { product: Product } ], shipments: [Shipment], payments: [Payment] }`.
After:
- `Order { id, customerId, lines: [OrderLine(productId, qty, unitPrice)], status, version }`
- `Shipment { id, orderId, ... }` (separate lifecycle, other team)
- `Payment { id, orderId, ... }` (separate consistency needs)
Events: `OrderPlaced` -> Payments authorises; `PaymentCaptured` -> Order marks paid; `ShipmentDispatched` -> Order marks shipped.

## Contention

- Hot aggregates (a flash-sale product's stock) need splitting (stock per warehouse/bucket), reservations, or a different
  model (counters with conditional updates).
- Measure: version conflict rate per aggregate type; retries hide it until they don't.

## Cross-aggregate rules

| Approach | When |
|----------|------|
| Eventual consistency via domain events | Business tolerates seconds/minutes |
| Process manager / saga | Multi-step with compensation |
| Reservation aggregate | Shared limits (credit, seats, stock) |
| Database constraint | Uniqueness |
| Redraw boundary | The rule truly needs atomicity and data is small |

## Aggregate Design Canvas (DDD Crew)

Name, description, state transitions, enforced invariants, corrective policies, handled commands, created events,
throughput (commands per second, concurrent users per instance), size (events/entities per instance, growth).

## Sources

Vaughn Vernon, "Effective Aggregate Design" parts I-III (2011) and *Implementing Domain-Driven Design*; Eric Evans,
*Domain-Driven Design*; DDD Crew Aggregate Design Canvas.
