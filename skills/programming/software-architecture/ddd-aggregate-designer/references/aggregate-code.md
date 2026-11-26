# Aggregate Code

## Java

```java
public final class Order {
  private final OrderId id; private final CustomerId customerId;
  private final List<OrderLine> lines = new ArrayList<>(); private OrderStatus status = OrderStatus.DRAFT;
  private long version; private final List<DomainEvent> events = new ArrayList<>();

  public void addLine(ProductId product, Quantity qty, Money unitPrice) {
    if (status != OrderStatus.DRAFT) throw new OrderNotEditable(id);
    if (lines.size() >= 200) throw new TooManyLines(id);
    lines.add(new OrderLine(product, qty, unitPrice));
  }
  public void place() {
    if (lines.isEmpty()) throw new EmptyOrder(id);
    status = OrderStatus.PLACED;
    events.add(new OrderPlaced(id, customerId, total()));
  }
  public Money total() { return lines.stream().map(OrderLine::subtotal).reduce(Money.ZERO, Money::add); }
  public List<OrderLine> lines() { return List.copyOf(lines); }          // no external mutation
  public List<DomainEvent> pullEvents() { var e = List.copyOf(events); events.clear(); return e; }
}
public record Money(BigDecimal amount, Currency currency) { /* add() checks currency, scale */ }
```
JPA: `@Version long version;` gives optimistic locking.

## C#

Private setters, `IReadOnlyCollection<OrderLine> Lines => _lines.AsReadOnly();`, EF Core `[ConcurrencyCheck]`/row
version, records for value objects.

## TypeScript

```ts
export class Order {
  private constructor(readonly id: OrderId, private lines: OrderLine[], private status: Status, readonly version: number) {}
  static create(id: OrderId) { return new Order(id, [], "draft", 0); }
  addLine(line: OrderLine) { if (this.status !== "draft") throw new OrderNotEditable(this.id); this.lines.push(line); }
}
// repository save: UPDATE orders SET ..., version = version + 1 WHERE id = $1 AND version = $2  (0 rows -> ConcurrencyError)
```

## Python

`@dataclass(frozen=True)` value objects; aggregate methods raise domain exceptions; repository compares versions on save.

## Repository rules

- One repository per aggregate root; load and save whole aggregates.
- No repositories for child entities.
- Queries for screens go to read models, not through aggregates.
- Save publishes (or hands to the outbox) the aggregate's pulled events.
