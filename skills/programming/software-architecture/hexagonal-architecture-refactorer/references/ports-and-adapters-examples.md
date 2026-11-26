# Ports and Adapters Examples

## Java / Spring

```java
// application/port/out/LoadAccountPort.java
public interface LoadAccountPort { Account load(AccountId id); }
// application/port/in/SendMoneyUseCase.java
public interface SendMoneyUseCase { void send(SendMoneyCommand cmd); }
// application/SendMoneyService.java (no Spring annotations needed in the core; register in config)
public final class SendMoneyService implements SendMoneyUseCase { ... }
// adapter/out/persistence/AccountPersistenceAdapter.java
@Component class AccountPersistenceAdapter implements LoadAccountPort { private final AccountJpaRepository repo; ... }
// config: @Bean SendMoneyUseCase sendMoney(LoadAccountPort load, UpdateAccountPort update) { return new SendMoneyService(load, update); }
```

## TypeScript

```ts
export interface OrderRepository { add(order: Order): Promise<void>; get(id: OrderId): Promise<Order | undefined> }
export class PlaceOrder { constructor(private orders: OrderRepository, private clock: Clock) {} async execute(cmd: PlaceOrderCmd) { ... } }
export class PrismaOrderRepository implements OrderRepository { constructor(private prisma: PrismaClient) {} ... }
// main.ts
const placeOrder = new PlaceOrder(new PrismaOrderRepository(prisma), systemClock);
app.post("/orders", async (req, res) => res.status(201).json(await placeOrder.execute(toCmd(req.body))));
```
NestJS: bind ports with injection tokens (`{ provide: ORDER_REPOSITORY, useClass: PrismaOrderRepository }`).

## Python

`typing.Protocol` for ports (structural typing, no inheritance required); FastAPI dependencies as the composition root
(`Depends(get_place_order)` building adapters).

## Go

Interfaces defined in the consuming package (the core), implemented implicitly by adapters; wire in `main.go`
(or with google/wire).
```go
package app
type OrderRepository interface { Add(ctx context.Context, o domain.Order) error }
type PlaceOrder struct { Orders OrderRepository; Clock func() time.Time }
```

## C#

Ports as interfaces in the Application project; adapters in Infrastructure; registration in `Program.cs`
(`services.AddScoped<IOrderRepository, EfOrderRepository>()`); domain project references nothing.

## Port design rules

- Named for the core's intent (`Payments.charge`), not the vendor (`StripeClient.createPaymentIntent`).
- Return domain types, never SDK or ORM types.
- Coarse enough to be meaningful; don't create a port per SQL query.

## Sources

Alistair Cockburn, "Hexagonal Architecture" (2005) and *Hexagonal Architecture Explained* (2024); Tom Hombergs,
*Get Your Hands Dirty on Clean Architecture*; Steve Freeman and Nat Pryce, *Growing Object-Oriented Software, Guided by
Tests*.
