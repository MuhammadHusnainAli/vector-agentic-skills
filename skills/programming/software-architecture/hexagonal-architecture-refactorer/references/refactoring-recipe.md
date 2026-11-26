# Refactoring Recipe

## Before

```python
@router.post("/orders")
def place_order(body: dict, db: Session = Depends(get_db)):
    customer = db.query(CustomerORM).get(body["customer_id"])
    if customer.blocked:
        raise HTTPException(403, "blocked")
    total = sum(i["qty"] * db.query(ProductORM).get(i["sku"]).price for i in body["items"])
    if total > customer.credit_limit:
        raise HTTPException(422, "over limit")
    order = OrderORM(customer_id=customer.id, total=total, created_at=datetime.utcnow())
    db.add(order); db.commit()
    stripe.PaymentIntent.create(amount=int(total * 100), currency="eur", customer=customer.stripe_id)
    return {"id": order.id}
```
Rules, persistence, payment and time are tangled; testing the credit-limit rule needs a database and Stripe.

## Steps (tests green after each)

1. **Characterisation tests** at the HTTP level for current behaviour.
2. **Extract the use case**: move the body into `PlaceOrder.execute(cmd)` called by the controller (still using ORM).
3. **Introduce out ports** for what the use case needs: `Customers.get(id)`, `Catalogue.prices(skus)`, `Orders.add(order)`,
   `Payments.charge(customer, amount)`, `Clock.now()`.
4. **Implement adapters** by moving the existing ORM/Stripe code behind those ports.
5. **Domain model**: `Order.place(customer, lines, prices, now)` enforces blocked/credit rules and returns an `Order`.
6. **Map at the edges**: controller maps JSON -> `PlaceOrderCommand`; repository maps `Order` <-> `OrderORM`.
7. **Core tests** with in-memory adapters; keep a few adapter integration tests.

## After

```python
class PlaceOrder:
    def __init__(self, customers: Customers, catalogue: Catalogue, orders: Orders, payments: Payments, clock: Clock): ...
    def execute(self, cmd: PlaceOrderCommand) -> OrderId:
        customer = self.customers.get(cmd.customer_id)
        order = Order.place(customer, cmd.lines, self.catalogue.prices(cmd.skus), self.clock.now())
        self.orders.add(order)
        self.payments.charge(customer, order.total)
        return order.id
```

## Testing strategy

| Level | What | Speed |
|-------|------|-------|
| Domain/use case | Rules with in-memory adapters | Milliseconds, most tests |
| Adapter | Repository against real DB (Testcontainers), HTTP client against a stub server | Seconds |
| End-to-end | A few flows through HTTP | Slowest, fewest |

## Folder layouts

```
python/ts:  orders/{domain, application (use cases + ports), adapters/{http, persistence, payments}}, main.py (composition root)
java:       com.acme.orders.{domain, application.port.in, application.port.out, adapter.in.web, adapter.out.persistence}
go:         internal/orders/{domain, app}, internal/adapters/{httpapi, postgres}, cmd/server/main.go
```
