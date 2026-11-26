# Repository Patterns

## Shape

```python
class OrderRepository(Protocol):
    def get(self, order_id: OrderId) -> Order | None: ...
    def get_for_update(self, order_id: OrderId) -> Order: ...                 # locks / version check
    def list_for_customer(self, customer_id: CustomerId, cursor: Cursor | None, limit: int = 50) -> Page[OrderSummary]: ...
    def add(self, order: Order) -> None: ...
    def save(self, order: Order) -> None: ...                                 # optimistic lock on version
```
Use-case-named methods (`list_for_customer`) instead of a generic `find(**filters)` keep queries known, indexed and
reviewed.

## Unit of work and transactions

The application service owns the transaction:
```python
def cancel_order(order_id):
    with uow:                                   # begins transaction, provides repositories bound to it
        order = uow.orders.get_for_update(order_id)
        order.cancel()                          # domain logic on the entity
        uow.orders.save(order)
        uow.outbox.add(OrderCancelled(order.id))
    # commit happened; external calls (emails, payments) after commit or via outbox
```

## SQLAlchemy 2.0

```python
class SqlOrderRepository:
    def __init__(self, session: Session, tenant_id: str): self.s, self.t = session, tenant_id
    def list_for_customer(self, customer_id, cursor, limit=50):
        q = (select(Order.id, Order.status, Order.total, Order.created_at)
             .where(Order.tenant_id == self.t, Order.customer_id == customer_id)
             .order_by(Order.created_at.desc(), Order.id.desc()).limit(limit + 1))
        if cursor: q = q.where(tuple_(Order.created_at, Order.id) < (cursor.created_at, cursor.id))
        rows = self.s.execute(q).all()
        return Page.from_rows(rows, limit)
    def get_with_lines(self, order_id):
        return self.s.scalars(select(Order).options(selectinload(Order.lines))
                              .where(Order.tenant_id == self.t, Order.id == order_id)).one_or_none()
```
Set `lazy="raise"` on relationships so accidental lazy loads fail in tests.

## Prisma

```ts
export const orderRepo = (db: PrismaClient, tenantId: string) => ({
  listForCustomer: (customerId: string, cursor?: string, take = 50) =>
    db.order.findMany({ where: { tenantId, customerId }, orderBy: [{ createdAt: "desc" }, { id: "desc" }],
                        take: take + 1, ...(cursor && { cursor: { id: cursor }, skip: 1 }),
                        select: { id: true, status: true, total: true, createdAt: true } }),
});
```
Prisma client extensions can inject `tenantId` into every query.

## JPA / Hibernate

- Fetch joins or `@EntityGraph` per repository method; default associations to `LAZY`; `@BatchSize` as a safety net.
- `@Version` for optimistic locking; handle `OptimisticLockException` with retry or 409.
- Projections (interface or DTO) for list views; `Pageable` with keyset via Spring Data's `ScrollPosition` (keyset scrolling).
- Hibernate filters or `@TenantId` (Hibernate 6) for tenant scoping.

## EF Core

`AsNoTracking()` for reads, `Include`/`AsSplitQuery` for related data, global query filters for tenants and soft deletes,
`ExecuteUpdate`/`ExecuteDelete` for bulk, concurrency tokens (`[Timestamp]`/rowversion).

## GORM / sqlc (Go)

GORM: `Preload`, `Select`, `Scopes` for tenants; sqlc: write SQL, get typed functions (good for hot paths), keep the
tenant parameter mandatory in each query.

## Optimistic locking

```sql
UPDATE orders SET status = :status, version = version + 1 WHERE id = :id AND version = :expected_version
-- 0 rows updated -> concurrent modification: reload and retry, or return 409/412
```
